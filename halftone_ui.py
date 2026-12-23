from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QPushButton,
                             QLabel, QSlider, QGroupBox, QCheckBox, QComboBox,
                             QGraphicsView, QGraphicsScene, QGraphicsPixmapItem,
                             QDialog, QScrollArea, QToolButton, QTabWidget,
                             QDoubleSpinBox, QSpinBox, QFrame, QGridLayout, QStyle, QStyleOptionButton,
                             QSizePolicy, QMessageBox)
from PyQt6.QtCore import Qt, QUrl, QSize, pyqtSignal
from PyQt6.QtGui import QIcon, QPixmap, QPainter, QDesktopServices, QColor, QBrush, QPen
from PIL.ImageQt import ImageQt
from PIL import Image
from presets import DEFAULTS, BUILTINS
import texts
import style
from simple import FABRICS, STYLES

VERSION = '0.008'

# Names the controller uses for each setting's widget.
WIDGET_NAMES = dict(shape_name='combo_shape', lpi='spin_lpi', angle='slider_angle',
                    halftone_entire='chk_halftone_entire', tone_floor='slider_floor', tone_invert='chk_invert',
                    dither_method='combo_dither', alpha_halftone='chk_alpha_halftone', antialias='chk_antialias',
                    min_dot_px='spin_min_dot', black_tolerance='slider_tolerance',
                    white_tolerance='slider_white_tolerance', garment_tolerance='slider_garment_tolerance',
                    ink_reduction='slider_reduction', reduction_target='combo_reduction_target',
                    tone_enabled='chk_tones', shadow_reduction='slider_shadows',
                    midtone_reduction='slider_midtones', light_reduction='slider_lights',
                    shadow_boost='slider_shadow_boost', protect_details='chk_details',
                    detail_strength='slider_details', detail_width_mm='spin_detail_width',
                    protect_highlights='chk_highlights', highlight_strength='slider_highlights',
                    preserve_glow='chk_glow', glow_strength='slider_glow', clean_haze='chk_clean_haze',
                    haze_threshold='slider_haze_threshold', output_dpi='spin_dpi')
SPINS = ('lpi', 'min_dot_px', 'detail_width_mm', 'output_dpi')


class StudioCheckBox(QCheckBox):
    def paintEvent(self, event):
        super().paintEvent(event)
        if self.isChecked():
            option = QStyleOptionButton()
            self.initStyleOption(option)
            rect = self.style().subElementRect(QStyle.SubElement.SE_CheckBoxIndicator, option, self)
            painter = QPainter(self)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setPen(QPen(QColor('#12372d'), 2, Qt.PenStyle.SolidLine,
                                Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            painter.drawLine(rect.left() + 4, rect.top() + 8, rect.left() + 7, rect.top() + 11)
            painter.drawLine(rect.left() + 7, rect.top() + 11, rect.left() + 13, rect.top() + 5)
            painter.end()


class StudioComboBox(QComboBox):
    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(QColor('#a7bed7'), 1.5, Qt.PenStyle.SolidLine,
                            Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        x, y = self.width() - 15, self.height() // 2
        painter.drawLine(x - 4, y - 2, x, y + 2)
        painter.drawLine(x, y + 2, x + 4, y - 2)
        painter.end()


class AboutDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f'About Espadan DTF Studio - Pro Edition - {VERSION}')
        self.setFixedSize(460, 250)
        self.setStyleSheet(style.MAIN_WINDOW)
        layout = QVBoxLayout(self)
        label = QLabel(style.ABOUT_HTML_CONTENT)
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(label)
        row = QHBoxLayout()
        self.btn_github = QPushButton('GitHub')
        self.btn_github.setStyleSheet(style.BTN_GITHUB)
        self.btn_github.clicked.connect(lambda: QDesktopServices.openUrl(
            QUrl('https://github.com/imanshirani/Espadan-DTF-Studio')))
        self.btn_paypal = QPushButton('Donate (PayPal)')
        self.btn_paypal.setStyleSheet(style.BTN_PAYPAL)
        self.btn_paypal.clicked.connect(lambda: QDesktopServices.openUrl(
            QUrl('https://www.paypal.com/donate/?hosted_button_id=LAMNRY6DDWDC4')))
        row.addWidget(self.btn_github)
        row.addWidget(self.btn_paypal)
        layout.addLayout(row)


class ZoomableView(QGraphicsView):
    view_changed = pyqtSignal(object)

    def __init__(self):
        super().__init__()
        self.scene = QGraphicsScene(self)
        self.setScene(self.scene)
        self.pixmap_item = QGraphicsPixmapItem()
        self.scene.addItem(self.pixmap_item)
        self.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setMinimumSize(230, 350)
        self.is_first_load = True
        self.preview_background = 'transparent'
        self.horizontalScrollBar().valueChanged.connect(self.notify_view)
        self.verticalScrollBar().valueChanged.connect(self.notify_view)

    def notify_view(self, *_):
        self.view_changed.emit(self)

    def set_preview_background(self, background):
        self.preview_background = background
        if background == 'transparent':
            tile = QPixmap(24, 24)
            tile.fill(QColor('#e2e5e9'))
            painter = QPainter(tile)
            painter.fillRect(0, 0, 12, 12, QColor('#b9bec6'))
            painter.fillRect(12, 12, 12, 12, QColor('#b9bec6'))
            painter.end()
            self.setBackgroundBrush(QBrush(tile))
        else:
            self.setBackgroundBrush(QBrush(QColor(background)))
        self.viewport().update()

    def drawBackground(self, painter, rect):
        if self.preview_background == 'transparent':
            # Checker size stays readable at every image zoom level.
            painter.save()
            painter.resetTransform()
            painter.fillRect(self.viewport().rect(), self.backgroundBrush())
            painter.restore()
        else:
            super().drawBackground(painter, rect)

    def set_image(self, pixmap):
        resized = self.pixmap_item.pixmap().size() != pixmap.size()
        self.pixmap_item.setPixmap(pixmap)
        self.scene.setSceneRect(self.pixmap_item.boundingRect())
        if self.is_first_load or resized:
            self.fit_image()
            self.is_first_load = False

    def fit_image(self):
        if not self.pixmap_item.pixmap().isNull():
            self.fitInView(self.scene.sceneRect(), Qt.AspectRatioMode.KeepAspectRatio)
            self.notify_view()

    def actual_size(self):
        center = self.mapToScene(self.viewport().rect().center())
        self.resetTransform()
        self.centerOn(center)
        self.notify_view()

    def wheelEvent(self, event):
        if not event.angleDelta().y():
            return
        factor = 1.15 if event.angleDelta().y() > 0 else 1 / 1.15
        scale = self.transform().m11() * factor
        if .02 <= scale <= 64:
            self.scale(factor, factor)
            self.notify_view()


class HalftoneUI(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f'Espadan DTF Studio - Pro Edition - {VERSION}')
        self.resize(1280, 900)
        self.setMinimumSize(950, 650)
        self.setStyleSheet(style.MAIN_WINDOW)
        self.config_widgets = {}
        self.slider_titles = {}
        self._syncing = False
        self.init_ui()

    def register(self, key, widget):
        self.config_widgets[key] = widget
        return widget

    def note(self, text):
        label = QLabel(text)
        label.setObjectName('muted')
        label.setWordWrap(True)
        return label

    def group(self, title, parent_layout):
        group = QGroupBox(title)
        layout = QVBoxLayout(group)
        layout.setContentsMargins(16, 25, 16, 14)
        layout.setSpacing(9)
        parent_layout.addWidget(group)
        return layout

    def slider(self, key, label, layout, tooltip=''):
        title = QLabel(label)
        slider = self.register(key, QSlider(Qt.Orientation.Horizontal))
        self.slider_titles[key] = title
        slider.setRange(0, 100)
        slider.setValue(DEFAULTS[key])
        if tooltip:
            slider.setToolTip(tooltip)
            title.setToolTip(tooltip)
        layout.addWidget(title)
        layout.addWidget(slider)
        slider.valueChanged.connect(lambda value: title.setText(f'{label}: {value}%'))
        title.setText(f'{label}: {slider.value()}%')
        return slider, title

    def check(self, key, text, layout, tooltip=''):
        widget = self.register(key, StudioCheckBox(text))
        widget.setChecked(DEFAULTS[key])
        widget.setToolTip(tooltip)
        layout.addWidget(widget)
        return widget

    def spin(self, key, label, low, high, layout, suffix='', decimals=1, tooltip=''):
        row = QHBoxLayout()
        title = QLabel(label)
        if tooltip:
            title.setToolTip(tooltip)
        row.addWidget(title)
        if isinstance(DEFAULTS[key], int):
            widget = QSpinBox()
        else:
            widget = QDoubleSpinBox()
            widget.setDecimals(decimals)
        self.register(key, widget)
        if tooltip:
            widget.setToolTip(tooltip)
        widget.setRange(low, high)
        widget.setValue(DEFAULTS[key])
        widget.setSuffix(suffix)
        widget.setMinimumWidth(100)
        row.addWidget(widget)
        layout.addLayout(row)
        return widget

    def init_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(16)
        header = QHBoxLayout()
        brand = QVBoxLayout()
        title = QLabel('ESPADAN  /  DTF STUDIO')
        title.setObjectName('brand')
        brand.addWidget(title)
        brand.addWidget(self.note('Menos tinta. Más detalle.'))
        header.addLayout(brand)
        header.addStretch()
        self.btn_load = QPushButton('Abrir arte')
        self.btn_load.setToolTip('Abre tu diseño (PNG, JPG o TIFF).')
        self.btn_save = QPushButton('Exportar para imprimir')
        self.btn_save.setToolTip('Guarda el archivo listo para imprimir (PNG o TIFF).')
        self.btn_save.setObjectName('primary')
        self.btn_save.setEnabled(False)
        self.btn_vector = QPushButton('Exportar para Vector Magic')
        self.btn_vector.setToolTip('Guarda el arte sin fondo y sin trama fina, listo para vectorizar.')
        self.btn_vector.setEnabled(False)
        self.btn_sheet = QPushButton('Hoja y costos')
        self.btn_sheet.setToolTip('Acomoda varios diseños en el film y calcula cuánto cuesta.')
        header.addWidget(self.btn_load)
        self.btn_strip = QPushButton('Tira de prueba')
        self.btn_strip.setToolTip('Guarda una hoja pequeña con tramas, líneas y letras para que la imprima tu maquila.')
        header.addWidget(self.btn_strip)
        header.addWidget(self.btn_sheet)
        header.addWidget(self.btn_vector)
        header.addWidget(self.btn_save)
        root.addLayout(header)
        body = QHBoxLayout()
        body.setSpacing(18)
        root.addLayout(body, 1)
        sidebar = QWidget()
        sidebar_layout = QVBoxLayout(sidebar)
        sidebar_layout.setContentsMargins(0, 0, 5, 0)
        sidebar_layout.setSpacing(12)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(sidebar)
        sidebar_column = QWidget()
        sidebar_column.setFixedWidth(355)
        sidebar_column_layout = QVBoxLayout(sidebar_column)
        sidebar_column_layout.setContentsMargins(0, 0, 0, 0)
        sidebar_column_layout.setSpacing(12)
        sidebar_column_layout.addWidget(scroll, 1)
        body.addWidget(sidebar_column)

        self.init_simple(sidebar_layout)

        self.btn_advanced = QToolButton()
        self.btn_advanced.setText('Ajustes avanzados')
        self.btn_advanced.setCheckable(True)
        self.btn_advanced.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.btn_advanced.setArrowType(Qt.ArrowType.RightArrow)
        self.btn_advanced.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        sidebar_layout.addWidget(self.btn_advanced)
        self.advanced_box = QWidget()
        advanced_layout = QVBoxLayout(self.advanced_box)
        advanced_layout.setContentsMargins(0, 0, 0, 0)
        sidebar_layout.addWidget(self.advanced_box)
        self.advanced_box.hide()
        self.btn_advanced.toggled.connect(self.toggle_advanced)
        preset_layout = self.group('Recetas y configuraciones', advanced_layout)
        preset_layout.addWidget(self.note('Cambia una cosa a la vez y mira la vista previa.'))
        self.combo_preset = StudioComboBox()
        self.combo_preset.addItem('Ajustes propios', None)
        for name in BUILTINS:
            if name in texts.RECIPES:
                self.combo_preset.addItem(texts.RECIPES[name], name)
        preset_layout.addWidget(self.combo_preset)
        self.btn_reset = QPushButton('Volver a lo recomendado')
        preset_layout.addWidget(self.btn_reset)
        preset_row = QHBoxLayout()
        self.btn_save_preset = QPushButton('Guardar')
        self.btn_save_preset.setToolTip('Guarda estos ajustes en un archivo para usarlos después.')
        self.btn_load_preset = QPushButton('Cargar')
        self.btn_load_preset.setToolTip('Carga ajustes guardados.')
        preset_row.addWidget(self.btn_save_preset)
        preset_row.addWidget(self.btn_load_preset)
        preset_layout.addLayout(preset_row)
        self.init_advanced(advanced_layout)
        sidebar_layout.addStretch()
        self.btn_about = QPushButton(f'Acerca de · {VERSION}')
        self.btn_about.setObjectName('aboutSupport')
        self.btn_about.clicked.connect(self.show_about_dialog)
        self.btn_guide = QPushButton('? Guía rápida')
        self.btn_guide.setToolTip('Explica los pasos y cada control.')
        self.btn_guide.clicked.connect(self.show_guide)
        sidebar_column_layout.addWidget(self.btn_about)
        sidebar_column_layout.addWidget(self.btn_guide)

        preview = QVBoxLayout()
        body.addLayout(preview, 1)
        toolbar = QHBoxLayout()
        self.lbl_file = QLabel('Sin arte abierto')
        self.lbl_file.setObjectName('muted')
        self.lbl_file.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.lbl_file.setMaximumWidth(300)
        toolbar.addWidget(self.lbl_file, 1)
        self.combo_garment = self.register('background', StudioComboBox())
        for name, value in [('Fondo negro', '#000000'), ('Fondo blanco', '#ffffff'), ('Sin fondo', 'transparent')]:
            self.combo_garment.addItem(name, value)
        self.combo_garment.setCurrentIndex(2)
        self.combo_garment.setToolTip('Preview background only. Export stays transparent.')
        toolbar.addWidget(self.combo_garment)
        self.btn_compare = QPushButton('Antes / Después')
        self.btn_compare.setCheckable(True)
        self.btn_compare.setToolTip('Toggle side-by-side Before/After comparison.')
        toolbar.addWidget(self.btn_compare)
        self.chk_show_knockout = QCheckBox('Ver lo borrado')
        self.chk_show_knockout.setToolTip('Highlight removed (knocked-out) areas in red on the preview.')
        toolbar.addWidget(self.chk_show_knockout)
        self.btn_fit = QPushButton('Ajustar')
        self.btn_fit.setToolTip('Fit the image to the view.')
        self.btn_actual = QPushButton('100%')
        self.btn_actual.setToolTip('Zoom to 100% (actual pixels).')
        toolbar.addWidget(self.btn_fit)
        toolbar.addWidget(self.btn_actual)
        preview.addLayout(toolbar)
        views = QHBoxLayout()
        views.setSpacing(12)
        self.original_panel = QWidget()
        original_layout = QVBoxLayout(self.original_panel)
        original_layout.setContentsMargins(0, 0, 0, 0)
        original_layout.addWidget(self.note('ORIGINAL'))
        self.original_view = ZoomableView()
        original_layout.addWidget(self.original_view, 1)
        self.original_panel.hide()
        views.addWidget(self.original_panel, 1)
        result_panel = QWidget()
        result_layout = QVBoxLayout(result_panel)
        result_layout.setContentsMargins(0, 0, 0, 0)
        result_layout.addWidget(self.note('ASÍ SE IMPRIME'))
        self.image_view = ZoomableView()
        result_layout.addWidget(self.image_view, 1)
        views.addWidget(result_panel, 1)
        preview.addLayout(views, 1)
        self.lbl_done = self.note('')
        preview.addWidget(self.lbl_done)
        self.lbl_render_status = QLabel('Abre un arte, elige camiseta y estilo, y exporta.')
        self.lbl_render_status.setObjectName('status')
        self.lbl_render_status.setWordWrap(True)
        preview.addWidget(self.lbl_render_status)
        self.btn_compare.toggled.connect(self.toggle_compare)
        self.btn_fit.clicked.connect(self.fit_views)
        self.btn_actual.clicked.connect(self.actual_views)
        for view in (self.image_view, self.original_view):
            view.set_preview_background('transparent')
            view.view_changed.connect(self.sync_views)

    def init_simple(self, parent_layout):
        layout = self.group('PASO A PASO', parent_layout)
        layout.addWidget(self.note('1. Toca "Abrir arte" (arriba).'))
        self.lbl_quality = self.note('')
        layout.addWidget(self.lbl_quality)
        layout.addWidget(QLabel('2. ¿En qué camiseta?'))
        self.combo_fabric = StudioComboBox()
        self.combo_fabric.addItems(list(FABRICS))
        layout.addWidget(self.combo_fabric)
        layout.addWidget(self.note(texts.FABRIC_HELP))
        self.chk_edge_only = self.check('edge_only', 'Quitar solo el fondo', layout, texts.EDGE_HELP)
        layout.addWidget(self.note(texts.EDGE_HELP))
        layout.addWidget(QLabel('3. ¿Qué estilo?'))
        # The combo keeps the value; the buttons are what people see.
        self.combo_style = StudioComboBox()
        self.combo_style.addItems(list(STYLES))
        self.combo_style.hide()
        layout.addWidget(self.combo_style)
        grid = QGridLayout()
        self.style_buttons = {}
        for position, name in enumerate(STYLES):
            button = QToolButton()
            first, _, rest = name.partition(' ')
            button.setText(f'{first}\n{rest}' if rest else first)
            button.setCheckable(True)
            button.setAutoExclusive(True)
            button.setToolTip(texts.STYLE_HELP[name])
            button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
            button.setIconSize(QSize(80, 80))
            button.setMinimumWidth(92)
            grid.addWidget(button, position // 3, position % 3)
            self.style_buttons[name] = button
        self.style_buttons[self.combo_style.currentText()].setChecked(True)
        layout.addLayout(grid)
        self.lbl_style_help = self.note(texts.STYLE_HELP[self.combo_style.currentText()])
        layout.addWidget(self.lbl_style_help)
        layout.addWidget(QLabel('4. ¿De qué tamaño?'))
        self.size_layout = QVBoxLayout()
        layout.addLayout(self.size_layout)
        layout.addWidget(self.note(texts.WIDTH_HELP))
        self.spin_choke = self.spin('choke_px', 'Recortar la orilla', 0, 3, layout, ' px', tooltip=texts.CHOKE_HELP)
        layout.addWidget(self.note(texts.CHOKE_HELP))
        layout.addWidget(QLabel('5. ¿Qué borde?'))
        layout.addWidget(self.note(texts.FINISH_HELP))
        self.combo_edge = self.register('edge_style', StudioComboBox())
        for value, label, _ in texts.FINISHES:
            self.combo_edge.addItem(label, value)
        self.combo_edge.hide()
        layout.addWidget(self.combo_edge)
        finishes = QGridLayout()
        self.finish_buttons = {}
        for position, (value, label, help_text) in enumerate(texts.FINISHES):
            button = QToolButton()
            button.setText(label)
            button.setCheckable(True)
            button.setAutoExclusive(False)
            button.setToolTip(help_text)
            button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
            button.setIconSize(QSize(80, 110))
            button.setMinimumWidth(92)
            finishes.addWidget(button, position // 3, position % 3)
            self.finish_buttons[value] = button
        self.finish_buttons['none'].setChecked(True)
        layout.addLayout(finishes)
        self.lbl_finish_help = self.note(texts.FINISHES[0][2])
        layout.addWidget(self.lbl_finish_help)
        layout.addWidget(QLabel('¿Cuánto?'))
        self.combo_amount = self.register('edge_amount', StudioComboBox())
        for value, label in texts.AMOUNTS:
            self.combo_amount.addItem(label, value)
        self.combo_amount.setCurrentIndex(1)
        layout.addWidget(self.combo_amount)

    def add_control(self, control, layout):
        key, label, help_text = control['key'], control['label'], control['help']
        if control['type'] == 'check':
            widget = self.check(key, label, layout, help_text)
        elif control['type'] == 'choice':
            title = QLabel(label)
            layout.addWidget(title)
            widget = self.register(key, StudioComboBox())
            for value, text in control['options']:
                widget.addItem(text, value)
            widget.setCurrentIndex(max(0, widget.findData(DEFAULTS[key])))
            widget.setToolTip(help_text)
            layout.addWidget(widget)
        elif key in SPINS:
            widget = self.spin(key, label, control['min'], control['max'], layout, control['unit'], 2,
                               tooltip=help_text)
        else:
            widget, title = self.slider(key, label, layout, help_text)
            widget.setRange(control['min'], control['max'])
            widget.setValue(DEFAULTS[key])
        layout.addWidget(self.note(help_text))
        setattr(self, WIDGET_NAMES[key], widget)
        return widget

    def init_advanced(self, parent_layout):
        for group_id, title in texts.GROUPS:
            layout = self.group(title, parent_layout)
            if group_id == 'color':
                self.chk_knockout = self.check('knockout_black', 'Quitar el negro', layout,
                                              'El negro no se imprime: lo pone la camiseta.')
                self.chk_knockout_white = self.check('knockout_white', 'Quitar el blanco', layout,
                                                    'El blanco no se imprime: lo pone la camiseta.')
                self.chk_knockout_garment = self.check('knockout_garment', 'Quitar el color de la camiseta', layout,
                                                      'El color que elijas no se imprime.')
                row = QHBoxLayout()
                self.btn_garment_color = QPushButton('Elegir color')
                self.btn_garment_color.setToolTip('El color de tu camiseta.')
                self.lbl_garment_color = QLabel('Sin color')
                self.lbl_garment_color.setObjectName('muted')
                row.addWidget(self.btn_garment_color)
                row.addWidget(self.lbl_garment_color)
                layout.addLayout(row)
            for control in texts.CONTROLS:
                if control['group'] != group_id:
                    continue
                self.add_control(control, layout)
                if control['key'] == 'shape_name':
                    self.btn_load_mask = QPushButton('Subir mi propia forma')
                    self.btn_load_mask.setToolTip('Una imagen pequeña que se repite como trama.')
                    layout.addWidget(self.btn_load_mask)
                    self.lbl_mask_status = self.note('Lo negro se imprime; lo blanco deja ver la tela.')
                    layout.addWidget(self.lbl_mask_status)
                if control['key'] == 'lpi':
                    self.chk_lpi = self.check('lpi_enabled', 'Medir la finura en LPI', layout,
                                              'Apagado: se mide en píxeles.')
                    self.lbl_size_val = QLabel('Tamaño de la trama: 30 px')
                    self.slider_size = self.register('pattern_size', QSlider(Qt.Orientation.Horizontal))
                    self.slider_size.setRange(5, 100)
                    self.slider_size.setValue(30)
                    self.slider_size.setToolTip('Más pequeño: trama más fina. Se usa cuando LPI está apagado.')
                    layout.addWidget(self.lbl_size_val)
                    layout.addWidget(self.slider_size)
            if group_id == 'limpieza':
                self.chk_print_size = self.check('print_size_enabled', 'Fijar el tamaño en centímetros', layout,
                                                 'Apagado: se respeta el tamaño original de la imagen.')
                self.lbl_print_size = self.note('El alto se calcula solo, sin deformar.')
                layout.addWidget(self.lbl_print_size)
        self.spin_width = self.spin('print_width_cm', 'Ancho impreso', .1, 200, self.size_layout, ' cm', 1,
                                    tooltip=texts.WIDTH_HELP)

    def toggle_advanced(self, checked):
        self.advanced_box.setVisible(checked)
        self.btn_advanced.setArrowType(Qt.ArrowType.DownArrow if checked else Qt.ArrowType.RightArrow)

    def toggle_compare(self, checked):
        self.original_panel.setVisible(checked)
        self.layout().activate()
        self.fit_views()

    def fit_views(self):
        self._syncing = True
        self.image_view.fit_image()
        if self.original_panel.isVisible():
            self.original_view.fit_image()
        self._syncing = False

    def actual_views(self):
        self.image_view.actual_size()
        self.original_view.actual_size()

    def sync_views(self, view):
        if self._syncing or not self.original_panel.isVisible():
            return
        self._syncing = True
        peer = self.original_view if view is self.image_view else self.image_view
        peer.setTransform(view.transform())
        peer.centerOn(view.mapToScene(view.viewport().rect().center()))
        self._syncing = False

    def update_image_display(self, pil_img, original=None):
        self._syncing = True
        self.image_view.set_image(QPixmap.fromImage(ImageQt(pil_img)))
        if original is not None:
            before = original if original.size == pil_img.size else original.resize(pil_img.size, Image.Resampling.LANCZOS)
            self.original_view.set_image(QPixmap.fromImage(ImageQt(before)))
        self._syncing = False
        self.sync_views(self.image_view)

    def closeEvent(self, event):
        if hasattr(self, 'shutdown'):
            self.shutdown()
        super().closeEvent(event)

    def show_about_dialog(self):
        AboutDialog(self).exec()

    def show_guide(self):
        lines = ['<b>Pasos</b><ol>']
        lines += [f'<li><b>{title}.</b> {text}</li>' for title, text in texts.GUIDE]
        lines.append('</ol><b>Estilos</b><ul>')
        lines += [f'<li><b>{name}:</b> {text}</li>' for name, text in texts.STYLE_HELP.items()]
        lines.append('</ul>')
        for group_id, title in texts.GROUPS:
            lines.append(f'<b>{title}</b><ul>')
            lines += [f"<li><b>{c['label']}:</b> {c['help']}</li>" for c in texts.CONTROLS if c['group'] == group_id]
            lines.append('</ul>')
        dialog = QDialog(self)
        dialog.setWindowTitle('Guía rápida')
        dialog.resize(560, 620)
        dialog.setStyleSheet(style.MAIN_WINDOW)
        layout = QVBoxLayout(dialog)
        label = self.note(''.join(lines))
        label.setTextFormat(Qt.TextFormat.RichText)
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setWidget(label)
        layout.addWidget(area)
        dialog.exec()
