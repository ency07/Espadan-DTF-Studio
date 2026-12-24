import sys
from pathlib import Path
import numpy as np
from PIL import Image
from PyQt6.QtWidgets import QApplication, QInputDialog, QFileDialog, QMessageBox, QCheckBox, QComboBox, QColorDialog
from PyQt6.QtCore import QThread, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QIcon, QPixmap
from halftone_ui import HalftoneUI
from halftone_core import HalftoneProcessor
import preflight
import presets
from PIL.ImageQt import ImageQt
import previews
import texts
import vector_prep
from simple import FABRICS, STYLES
from sheet_ui import SheetDialog


class RenderWorker(QThread):
    completed = pyqtSignal(int, object, str)

    def __init__(self, revision, image, settings):
        super().__init__()
        self.revision, self.image, self.settings = revision, image, settings

    def run(self):
        try:
            result = HalftoneProcessor.process_image(self.image, cancelled=self.isInterruptionRequested, **self.settings)
            self.completed.emit(self.revision, result, '')
        except Exception as error:
            self.completed.emit(self.revision, None, str(error))


class HalftoneApp:
    def __init__(self):
        self.app = QApplication.instance() or QApplication(sys.argv)
        self.ui = HalftoneUI()
        self.current_image_path = None
        self.source_image = None
        self.custom_mask_path = None
        self.garment_knockout_color = None
        self.processed_image = None
        self.worker = None
        self.revision = 0
        self.pending = False
        self.closing = False
        self.applying_preset = False
        self.timer = QTimer(self.ui)
        self.timer.setSingleShot(True)
        self.timer.setInterval(180)
        self.timer.timeout.connect(self.start_render)
        self.ui.shutdown = self.shutdown
        self.connect_signals()
        self.ui.show()

    def connect_signals(self):
        self.ui.btn_load.clicked.connect(self.load_image)
        self.ui.btn_load_mask.clicked.connect(self.load_mask)
        self.ui.btn_garment_color.clicked.connect(self.pick_garment_color)
        self.ui.btn_save.clicked.connect(self.save_image)
        self.ui.btn_vector.clicked.connect(self.export_vector)
        self.ui.btn_strip.clicked.connect(self.save_test_strip)
        self.ui.btn_sheet.clicked.connect(lambda: SheetDialog(self.ui).exec())
        self.ui.combo_fabric.activated.connect(self.apply_simple)
        self.ui.combo_style.activated.connect(self.apply_simple)
        for name, button in self.ui.style_buttons.items():
            button.clicked.connect(lambda _, chosen=name: self.choose_style(chosen))
        self.ui.btn_reset.clicked.connect(self.apply_simple)
        for value, button in self.ui.finish_buttons.items():
            button.clicked.connect(lambda _, chosen=value: self.choose_finish(chosen))
        self.ui.combo_amount.activated.connect(self.apply_simple)
        self.ui.combo_amount.activated.connect(self.refresh_finishes)
        self.ui.combo_fabric.activated.connect(self.refresh_finishes)
        self.ui.combo_fabric.activated.connect(self.refresh_thumbnails)
        self.ui.spin_width.editingFinished.connect(self.refresh_thumbnails)
        for key, widget in self.ui.config_widgets.items():
            if key == 'background':
                continue
            if isinstance(widget, QCheckBox):
                widget.stateChanged.connect(self.on_settings_changed)
            elif isinstance(widget, QComboBox):
                widget.currentIndexChanged.connect(self.on_settings_changed)
            else:
                widget.valueChanged.connect(self.on_settings_changed)
        self.ui.combo_garment.currentIndexChanged.connect(self.on_garment_changed)
        self.ui.combo_preset.currentIndexChanged.connect(self.select_preset)
        self.ui.btn_save_preset.clicked.connect(self.save_preset)
        self.ui.btn_load_preset.clicked.connect(self.load_preset)
        self.ui.chk_show_knockout.toggled.connect(lambda *_: self.refresh_preview())
        self.update_controls()

    def choose_style(self, name):
        self.ui.combo_style.setCurrentText(name)
        self.ui.lbl_style_help.setText(texts.STYLE_HELP[name])
        self.apply_simple()

    def choose_finish(self, value):
        self.ui.combo_edge.setCurrentIndex(self.ui.combo_edge.findData(value))
        self.apply_simple()

    def garment_fill(self):
        return {'Camiseta negra': '#000000', 'Camiseta blanca': '#ffffff',
                'Camiseta de color': self.garment_knockout_color}.get(self.ui.combo_fabric.currentText()) or '#808080'

    def refresh_finishes(self, *_):
        """Show the open art with each edge finish."""
        if self.source_image is None:
            return
        shown = previews.finish_samples(self.source_image, self.ui.combo_amount.currentData())
        for value, image in shown.items():
            backed = Image.new('RGBA', image.size, self.garment_fill())
            backed.alpha_composite(image)
            self.ui.finish_buttons[value].setIcon(QIcon(QPixmap.fromImage(ImageQt(backed))))

    def refresh_thumbnails(self, *_):
        """Show each style on a piece of the open art."""
        if self.source_image is None:
            return
        fabric = self.ui.combo_fabric.currentText()
        garment = {'Camiseta negra': '#000000', 'Camiseta blanca': '#ffffff',
                   'Camiseta de color': self.garment_knockout_color}.get(fabric) or '#808080'
        width = self.ui.spin_width.value()
        for name, button in self.ui.style_buttons.items():
            config = dict(presets.DEFAULTS, **FABRICS[fabric])
            config.update(STYLES[name], garment_color=self.garment_knockout_color)
            args = {key: value for key, value in config.items() if key in (
                'knockout_black', 'knockout_white', 'knockout_garment', 'black_tolerance', 'white_tolerance',
                'garment_color', 'garment_tolerance', 'tone_floor', 'tone_invert', 'antialias',
                'halftone_entire', 'shape_name', 'angle')}
            args['lpi'] = config['lpi']
            if args['knockout_garment'] and not args['garment_color']:
                args['knockout_garment'] = False
            try:
                sample = previews.sample(self.source_image, args, width)
            except Exception:
                button.setIcon(QIcon())
                continue
            backed = Image.new('RGBA', sample.size, garment)
            backed.alpha_composite(sample)
            button.setIcon(QIcon(QPixmap.fromImage(ImageQt(backed))))

    def apply_simple(self, *_):
        fabric = self.ui.combo_fabric.currentText()
        if fabric == 'Camiseta de color' and not self.garment_knockout_color:
            self.pick_garment_color()
        config = dict(presets.DEFAULTS, **FABRICS[fabric])
        config.update(STYLES[self.ui.combo_style.currentText()])
        config.update(print_size_enabled=True, print_width_cm=self.ui.spin_width.value(),
                      edge_only=self.ui.chk_edge_only.isChecked(), choke_px=self.ui.spin_choke.value(),
                      garment_color=self.garment_knockout_color,
                      edge_style=self.ui.combo_edge.currentData(), edge_amount=self.ui.combo_amount.currentData())
        self.apply_config(config)

    def update_quality(self):
        if self.source_image is None:
            return
        dpi = self.source_image.width / (self.ui.spin_width.value() / 2.54)
        if dpi >= 200:
            text, color = f'Calidad del arte a este tamaño: buena ({dpi:.0f} DPI reales).', '#00ca8b'
        elif dpi >= 150:
            text, color = f'Calidad justa ({dpi:.0f} DPI reales). Mejor un arte más grande.', '#ffb84d'
        else:
            text, color = f'Arte muy pequeño ({dpi:.0f} DPI reales): saldrá borroso.', '#ff6b6b'
        self.ui.lbl_quality.setText(text)
        self.ui.lbl_quality.setStyleSheet(f'color: {color};')

    def export_vector(self):
        if self.source_image is None:
            return
        options = {'Limpio (colores originales)': None, 'Líneas gruesas': 'line',
                   'Líneas onduladas': 'wave', 'Puntos gruesos': 'dot'}
        choice, accepted = QInputDialog.getItem(self.ui, 'Exportar para Vector Magic', '¿Cómo lo quieres?',
                                                list(options), 0, False)
        if not accepted:
            return
        path, _ = QFileDialog.getSaveFileName(self.ui, 'Guardar', 'para_vector_magic.png', 'PNG (*.png)')
        if not path:
            return
        if not path.lower().endswith('.png'):
            path += '.png'
        try:
            settings = self.config()
            shape = options[choice]
            clean = vector_prep.clean(self.source_image, settings)
            result = clean if shape is None else vector_prep.thick(self.source_image, settings, shape)
            result.save(path)
        except Exception as error:
            QMessageBox.warning(self.ui, 'No se pudo exportar', str(error))
            return
        colors = '<br>'.join(f'<span style="background:{c}">&nbsp;&nbsp;&nbsp;&nbsp;</span> {c} ({p}%)'
                             for c, p in vector_prep.palette(clean))
        QMessageBox.information(self.ui, 'Listo para Vector Magic',
                                'Guardado. En Vector Magic no agrandes la imagen. Si te pide colores, '
                                'elige "custom colors" y usa estos:<br><br>' + colors)

    def on_garment_changed(self, *_):
        for view in (self.ui.image_view, self.ui.original_view):
            view.set_preview_background(self.ui.combo_garment.currentData())

    def config(self):
        values = {}
        for key, widget in self.ui.config_widgets.items():
            if isinstance(widget, QCheckBox):
                values[key] = widget.isChecked()
            elif isinstance(widget, QComboBox):
                values[key] = widget.currentData()
            else:
                values[key] = widget.value()
        values['custom_mask_path'] = self.custom_mask_path
        values['garment_color'] = self.garment_knockout_color
        return values

    def apply_config(self, config):
        values = presets.validate(config)
        # Validate external resources before changing any controls.
        mask = values['custom_mask_path']
        if mask:
            HalftoneProcessor.load_image(mask)
        self.applying_preset = True
        try:
            for key, widget in self.ui.config_widgets.items():
                widget.blockSignals(True)
                try:
                    if isinstance(widget, QCheckBox):
                        widget.setChecked(values[key])
                    elif isinstance(widget, QComboBox):
                        index = widget.findData(values[key])
                        widget.setCurrentIndex(index)
                    else:
                        widget.setValue(values[key])
                finally:
                    widget.blockSignals(False)
            self.custom_mask_path = mask
            self.garment_knockout_color = values.get('garment_color')
            if self.garment_knockout_color:
                self.ui.btn_garment_color.setStyleSheet(f'background-color: {self.garment_knockout_color};')
                self.ui.lbl_garment_color.setText(self.garment_knockout_color)
            else:
                self.ui.btn_garment_color.setStyleSheet('')
                self.ui.lbl_garment_color.setText('Sin color')
            self.ui.lbl_mask_status.setText('Forma cargada.' if mask else 'Lo negro se imprime; lo blanco deja ver la tela.')
            self.on_garment_changed()
            self.on_settings_changed()
        finally:
            self.applying_preset = False

    def select_preset(self, *_):
        name = self.ui.combo_preset.currentData()
        if name is not None:
            # A recipe must not change the print size chosen on screen.
            current = self.config()
            kept = {key: current[key] for key in ('print_size_enabled', 'print_width_cm', 'output_dpi')}
            self.apply_config(dict(presets.DEFAULTS, **kept, **presets.BUILTINS[name]))

    def save_preset(self):
        path, _ = QFileDialog.getSaveFileName(self.ui, 'Guardar configuración', 'My_DTF_Preset.json', 'Preset (*.json)')
        if not path:
            return
        if not path.lower().endswith('.json'):
            path += '.json'
        try:
            presets.save(path, self.config())
        except Exception as error:
            QMessageBox.warning(self.ui, 'No se pudo guardar', str(error))

    def load_preset(self):
        path, _ = QFileDialog.getOpenFileName(self.ui, 'Cargar configuración', '', 'Preset (*.json)')
        if not path:
            return
        try:
            config = presets.load(path)
            mask = config.get('custom_mask_path')
            if mask and not Path(mask).is_absolute():
                config['custom_mask_path'] = str(Path(path).parent / mask)
            self.apply_config(config)
            self.ui.combo_preset.blockSignals(True)
            self.ui.combo_preset.setCurrentIndex(0)
            self.ui.combo_preset.blockSignals(False)
        except Exception as error:
            QMessageBox.warning(self.ui, 'No se pudo cargar', str(error))

    def load_image(self):
        path, _ = QFileDialog.getOpenFileName(self.ui, 'Abrir arte', '',
                                             'Images (*.png *.jpg *.jpeg *.tif *.tiff)')
        if not path:
            return
        try:
            image = HalftoneProcessor.load_image(path)
        except Exception as error:
            QMessageBox.warning(self.ui, 'No se pudo abrir', str(error))
            return
        first_load = self.source_image is None
        self.current_image_path, self.source_image = path, image
        self.ui.btn_vector.setEnabled(True)
        self.ui.image_view.is_first_load = True
        self.ui.original_view.is_first_load = True
        self.ui.lbl_file.setText(Path(path).name)
        self.ui.lbl_file.setToolTip(path)
        if not self.ui.chk_print_size.isChecked() and not self.ui.chk_lpi.isChecked():
            dpi = image.info.get('dpi', (300, 300))[0]
            if not np.isfinite(dpi) or not 72 <= dpi <= 1200:
                dpi = 300
            for widget, value in [(self.ui.spin_dpi, round(dpi)),
                                  (self.ui.spin_width, image.width / dpi * 2.54)]:
                widget.blockSignals(True)
                widget.setValue(value)
                widget.blockSignals(False)
        self.ui.update_image_display(image, image)
        self.processed_image = None
        if first_load:
            self.ui.spin_width.blockSignals(True)
            self.ui.spin_width.setValue(28)
            self.ui.spin_width.blockSignals(False)
            self.apply_simple()
        else:
            self.on_settings_changed()
        self.refresh_thumbnails()
        self.refresh_finishes()

    def load_mask(self):
        path, _ = QFileDialog.getOpenFileName(self.ui, 'Abrir mi forma', '',
                                             'Images (*.png *.jpg *.jpeg)')
        if not path:
            return
        try:
            HalftoneProcessor.load_image(path)
        except Exception as error:
            QMessageBox.warning(self.ui, 'No se pudo abrir la forma', str(error))
            return
        self.custom_mask_path = path
        self.ui.lbl_mask_status.setText('Forma cargada. Lo negro se imprime; lo blanco no.')
        self.ui.lbl_mask_status.setStyleSheet('color: #00ca8b; font-size: 11px;')
        self.ui.combo_shape.blockSignals(True)
        self.ui.combo_shape.setCurrentIndex(self.ui.combo_shape.findData('custom'))
        self.ui.combo_shape.blockSignals(False)
        self.on_settings_changed()

    def pick_garment_color(self):
        initial = QColor(self.garment_knockout_color) if self.garment_knockout_color else QColor('#111111')
        color = QColorDialog.getColor(initial, self.ui, 'Color de la camiseta')
        if not color.isValid():
            return
        self.garment_knockout_color = color.name()
        self.ui.btn_garment_color.setStyleSheet(f'background-color: {self.garment_knockout_color};')
        self.ui.lbl_garment_color.setText(self.garment_knockout_color)
        self.on_settings_changed()

    def on_settings_changed(self, *_):
        if not self.applying_preset:
            self.ui.combo_preset.blockSignals(True)
            self.ui.combo_preset.setCurrentIndex(0)
            self.ui.combo_preset.blockSignals(False)
        self.update_controls()
        self.update_quality()
        self.revision += 1
        if self.worker is not None:
            self.worker.requestInterruption()
        self.ui.btn_save.setEnabled(False)
        self.timer.stop()
        self.pending = False
        if self.ui.combo_shape.currentData() == 'custom' and not self.custom_mask_path:
            self.ui.lbl_mask_status.setText('Primero sube tu forma.')
            self.ui.lbl_render_status.setText('Falta tu forma: súbela o elige otra.')
            return
        if self.ui.chk_lpi.isChecked() and self.ui.spin_lpi.value() > self.ui.spin_dpi.value() / 3:
            self.ui.lbl_render_status.setText('La trama es demasiado fina: baja la finura o sube los DPI.')
            return
        if self.source_image is None:
            return
        self.pending = True
        self.ui.lbl_render_status.setText('Preparando la imagen…')
        self.timer.start()

    def update_controls(self):
        target = self.ui.combo_reduction_target.currentData()
        self.ui.slider_tolerance.setEnabled(self.ui.chk_knockout.isChecked() or target in ('black', 'both'))
        self.ui.slider_white_tolerance.setEnabled(self.ui.chk_knockout_white.isChecked() or target in ('white', 'both'))
        self.ui.slider_garment_tolerance.setEnabled(self.ui.chk_knockout_garment.isChecked())
        self.ui.slider_size.setEnabled(not self.ui.chk_lpi.isChecked())
        cell = (self.ui.spin_dpi.value() / self.ui.spin_lpi.value()
                if self.ui.chk_lpi.isChecked() else self.ui.slider_size.value())
        self.ui.lbl_size_val.setText(f'Tamaño de la trama: {cell:.1f} px')
        # Only one way to set the fineness is shown at a time.
        by_lpi = self.ui.chk_lpi.isChecked()
        self.ui.lbl_size_val.setVisible(not by_lpi)
        self.ui.slider_size.setVisible(not by_lpi)
        self.ui.spin_lpi.setEnabled(by_lpi)
        tones = self.ui.chk_tones.isChecked()
        self.ui.slider_reduction.setEnabled(not tones)
        for slider in (self.ui.slider_shadows, self.ui.slider_midtones, self.ui.slider_lights):
            slider.setEnabled(tones)
        for key, label in self.ui.slider_titles.items():
            control = texts.BY_KEY[key]
            label.setText(f"{control['label']}: {self.ui.config_widgets[key].value()}{control['unit']}")
        self.ui.slider_floor.setEnabled(self.ui.chk_halftone_entire.isChecked())
        self.ui.slider_glow.setEnabled(self.ui.chk_glow.isChecked())
        self.ui.slider_highlights.setEnabled(self.ui.chk_highlights.isChecked())
        self.ui.slider_details.setEnabled(self.ui.chk_details.isChecked())
        self.ui.spin_detail_width.setEnabled(self.ui.chk_details.isChecked())
        self.ui.slider_haze_threshold.setEnabled(self.ui.chk_clean_haze.isChecked())
        self.ui.spin_width.setEnabled(self.ui.chk_print_size.isChecked())
        self.ui.spin_dpi.setEnabled(self.ui.chk_print_size.isChecked() or self.ui.chk_lpi.isChecked())
        self.ui.spin_lpi.setEnabled(self.ui.chk_lpi.isChecked())
        name = self.ui.combo_style.currentText()
        self.ui.style_buttons[name].setChecked(True)
        chosen = self.ui.combo_edge.currentData()
        for value, button in self.ui.finish_buttons.items():
            button.setChecked(value == chosen)
        self.ui.lbl_finish_help.setText({k: h for k, _, h in texts.FINISHES}[chosen])
        self.ui.lbl_style_help.setText(texts.STYLE_HELP[name])
        self.ui.lbl_done.setText('Qué se le hace: ' + ' '.join(texts.summary(self.config()))
                                 if self.source_image is not None else '')
        if self.source_image is not None:
            if self.ui.chk_print_size.isChecked():
                width = self.ui.spin_width.value()
                height = width * self.source_image.height / self.source_image.width
                pixels = round(width / 2.54 * self.ui.spin_dpi.value())
                self.ui.lbl_print_size.setText(f'{width:.2f} × {height:.2f} cm · {pixels} px de ancho. El alto se calcula solo.')
            else:
                self.ui.lbl_print_size.setText(f'Tamaño original: {self.source_image.width} × {self.source_image.height} px.')

    def settings(self):
        config = self.config()
        dpi = config['output_dpi'] if config['print_size_enabled'] or config['lpi_enabled'] else (
            self.source_image.info.get('dpi', (300, 300))[0] if self.source_image else 300)
        return dict(pattern_size=self.ui.slider_size.value(), angle=self.ui.slider_angle.value(),
                    shape_name=self.ui.combo_shape.currentData(),
                    alpha_halftone=self.ui.chk_alpha_halftone.isChecked(),
                    knockout_black=self.ui.chk_knockout.isChecked(),
                    black_tolerance=self.ui.slider_tolerance.value(),
                    knockout_white=self.ui.chk_knockout_white.isChecked(),
                    white_tolerance=self.ui.slider_white_tolerance.value(),
                    knockout_garment=self.ui.chk_knockout_garment.isChecked(),
                    garment_color=self.garment_knockout_color,
                    garment_tolerance=self.ui.slider_garment_tolerance.value(),
                    custom_mask_path=self.custom_mask_path,
                    edge_only=config['edge_only'], choke_px=config['choke_px'],
                    edge_style=config['edge_style'], edge_amount=config['edge_amount'],
                    edge_depth=config.get('edge_depth', 100), edge_drop=config.get('edge_drop', 100),
                    wear_kind=config.get('wear_kind', 'none'), wear_amount=config.get('wear_amount', 2),
                    wear_size=config.get('wear_size', 100), wear_seed=config.get('wear_seed', 1),
                    wear_texture_path=config.get('wear_texture_path'), wear_invert=config.get('wear_invert', False),
                    color_brightness=config.get('color_brightness', 0), color_contrast=config.get('color_contrast', 0),
                    color_saturation=config.get('color_saturation', 0), color_auto=config.get('color_auto', False),
                    contour_mm=config.get('contour_mm', 0), contour_color=config.get('contour_color', '#ffffff'),
                    edge_shape_path=config.get('edge_shape_path'),
                    color_mode=config.get('color_mode', 'normal'), ink_count=config.get('ink_count', 4),
                    ink_colors=config.get('ink_colors', ''),
                    duo_dark=config.get('duo_dark', '#1b1b3a'), duo_light=config.get('duo_light', '#f2e6c9'),
                    tone_floor=config['tone_floor'], tone_invert=config['tone_invert'],
                    antialias=self.ui.chk_antialias.isChecked(),
                    min_dot_px=config['min_dot_px'],
                    halftone_entire=config['halftone_entire'],
                    dither_method=config['dither_method'],
                    ink_reduction=self.ui.slider_reduction.value(),
                    reduction_target=self.ui.combo_reduction_target.currentData(),
                    preserve_glow=config['preserve_glow'], protect_highlights=config['protect_highlights'],
                    protect_details=config['protect_details'], glow_strength=config['glow_strength'],
                    highlight_strength=config['highlight_strength'], detail_strength=config['detail_strength'],
                    detail_radius=max(1, min(15, round(config['detail_width_mm'] / 25.4 * dpi / 2))),
                    clean_haze=config['clean_haze'], haze_threshold=config['haze_threshold'],
                    shadow_boost=config['shadow_boost'],
                    tone_reduction=(config['shadow_reduction'], config['midtone_reduction'], config['light_reduction'])
                    if config['tone_enabled'] else None,
                    output_dpi=config['output_dpi'] if config['print_size_enabled'] or config['lpi_enabled'] else None,
                    print_width_cm=config['print_width_cm'] if config['print_size_enabled'] else None,
                    lpi=config['lpi'] if config['lpi_enabled'] else None)

    def start_render(self):
        if self.closing or not self.pending or self.worker is not None:
            return
        self.pending = False
        self.worker = RenderWorker(self.revision, self.source_image, self.settings())
        self.worker.completed.connect(self.render_completed)
        self.worker.finished.connect(self.worker_finished)
        self.worker.start()

    def render_completed(self, revision, result, error):
        if self.closing or revision != self.revision:
            return
        if error:
            self.processed_image = None
            self.ui.lbl_render_status.setText('No se pudo preparar. Cambia un ajuste o vuelve a abrir el arte.')
            QMessageBox.warning(self.ui, 'No se pudo preparar', error)
            return
        self.processed_image = result
        self.refresh_preview()
        issues = HalftoneProcessor.validate_result(result, self.source_image)
        if issues:
            self.ui.lbl_render_status.setText('Listo, con avisos: ' + '; '.join(issues))
            self.ui.btn_save.setEnabled(True)
            return
        original_alpha = np.asarray(self.source_image.getchannel('A'), dtype=np.float32).mean()
        result_alpha = np.asarray(result.getchannel('A'), dtype=np.float32).mean()
        change = (1 - result_alpha / original_alpha) * 100 if original_alpha else 0
        dpi = result.info.get('dpi')
        dpi_text = f'{dpi[0]:.0f} DPI' if dpi else 'DPI sin definir'
        active = [name for enabled, name in [(self.ui.chk_glow.isChecked(), 'resplandores'),
                  (self.ui.chk_highlights.isChecked(), 'brillos'), (self.ui.chk_details.isChecked(), 'líneas finas')]
                  if enabled]
        protections = f" · Protegido: {', '.join(active)}" if active else ''
        self.ui.lbl_render_status.setText(
            f'{result.width} × {result.height} px · {dpi_text} · Tinta ahorrada: {change:.0f}% aprox.{protections}')
        self.ui.btn_save.setEnabled(True)

    def worker_finished(self):
        self.worker.deleteLater()
        self.worker = None
        if self.pending and not self.closing and not self.timer.isActive():
            self.start_render()

    def refresh_preview(self):
        if self.processed_image is None or self.source_image is None:
            return
        display = self.processed_image
        try:
            if self.ui.chk_show_knockout.isChecked():
                src_a = np.asarray(self.source_image.getchannel('A'))
                res_a = np.asarray(self.processed_image.getchannel('A'))
                removed = (src_a > 0) & (res_a + 10 < src_a)
                arr = np.asarray(self.processed_image).copy()
                arr[removed, 0] = 255
                arr[removed, 1] = 60
                arr[removed, 2] = 60
                display = Image.fromarray(arr, 'RGBA')
        except Exception:
            display = self.processed_image
        self.ui.update_image_display(display, self.source_image)

    def review_before_saving(self):
        """Show what may print badly and ask. True means go ahead."""
        problems, marked = preflight.check(self.source_image, self.settings())
        if not problems:
            return True
        self.ui.update_image_display(marked, self.source_image)
        text = '\n\n'.join(problem['text'] for problem in problems)
        answer = QMessageBox.question(self.ui, 'Revisa antes de imprimir', text + '\n\n¿Guardar así?')
        self.refresh_preview()
        return answer == QMessageBox.StandardButton.Yes

    def save_test_strip(self):
        path, _ = QFileDialog.getSaveFileName(self.ui, 'Guardar tira de prueba', 'tira_de_prueba.png', 'PNG (*.png)')
        if not path:
            return
        if not path.lower().endswith('.png'):
            path += '.png'
        try:
            HalftoneProcessor.save_image(preflight.test_strip(), path)
        except Exception as error:
            QMessageBox.warning(self.ui, 'No se pudo guardar', str(error))

    def save_image(self):
        if self.processed_image is None or not self.ui.btn_save.isEnabled():
            return
        if not self.review_before_saving():
            return
        path, _ = QFileDialog.getSaveFileName(self.ui, 'Guardar para imprimir', 'DTF_Ready.png',
                                              'PNG/TIFF (*.png *.tif *.tiff)')
        if not path:
            return
        if not path.lower().endswith(('.png', '.tif', '.tiff')):
            path += '.png'
        try:
            HalftoneProcessor.save_image(self.processed_image, path)
        except Exception as error:
            QMessageBox.warning(self.ui, 'No se pudo guardar', str(error))

    def shutdown(self):
        self.closing = True
        self.timer.stop()
        if self.worker is not None:
            self.worker.requestInterruption()
            self.worker.wait()


if __name__ == '__main__':
    app = HalftoneApp()
    sys.exit(app.app.exec())
