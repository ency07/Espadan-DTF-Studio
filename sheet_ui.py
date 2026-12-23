"""Dialog for the film sheet: list designs, see the cost and export."""
from pathlib import Path
from PIL import Image
from PyQt6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QTableWidget,
                             QTableWidgetItem, QDoubleSpinBox, QSpinBox, QCheckBox, QFileDialog,
                             QMessageBox, QFormLayout, QHeaderView)
import sheet
import style


def money(value):
    return '$' + f'{value:,.0f}'.replace(',', '.')


class SheetDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle('Hoja de film y costos')
        self.resize(780, 620)
        self.setStyleSheet(style.MAIN_WINDOW)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel('1. Agrega los PNG ya preparados.  2. Pon ancho y copias.  3. Calcula y exporta.'))
        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(['Diseño', 'Ancho (cm)', 'Copias'])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.table, 1)
        row = QHBoxLayout()
        for text, action in (('Agregar diseños', self.add), ('Quitar seleccionado', self.remove)):
            button = QPushButton(text)
            button.clicked.connect(action)
            row.addWidget(button)
        layout.addLayout(row)
        form = QFormLayout()
        self.width = self.number(58, 10, 200, ' cm')
        self.length = self.number(100, 20, 300, ' cm')
        self.gap = self.number(5, 0, 50, ' mm')
        self.price = self.number(10000, 0, 1_000_000, '')
        self.margin = self.number(50, 0, 1000, ' %')
        for label, widget in (('Ancho útil del film (pregunta a la maquila)', self.width),
                              ('Largo máximo por hoja', self.length), ('Separación entre diseños', self.gap),
                              ('Precio por metro lineal (COP)', self.price), ('Margen de ganancia', self.margin)):
            form.addRow(label, widget)
        layout.addLayout(form)
        self.mirror = QCheckBox('Exportar en espejo (solo si la maquila lo pide)')
        layout.addWidget(self.mirror)
        self.summary = QLabel('')
        self.summary.setWordWrap(True)
        layout.addWidget(self.summary)
        row = QHBoxLayout()
        for text, action in (('Calcular', self.calculate), ('Exportar hoja', self.export)):
            button = QPushButton(text)
            button.clicked.connect(action)
            row.addWidget(button)
        layout.addLayout(row)

    def number(self, value, low, high, suffix):
        widget = QDoubleSpinBox()
        widget.setDecimals(0)
        widget.setRange(low, high)
        widget.setValue(value)
        widget.setSuffix(suffix)
        return widget

    def add(self):
        paths, _ = QFileDialog.getOpenFileNames(self, 'Diseños preparados', '', 'Imágenes (*.png *.tif *.tiff)')
        for path in paths:
            self.add_path(path)

    def add_path(self, path, width_cm=None, copies=1):
        with Image.open(path) as source:
            natural = sheet.natural_width_cm(source, sheet.trim(source))
        row = self.table.rowCount()
        self.table.insertRow(row)
        item = QTableWidgetItem(Path(path).name)
        item.setData(256, str(path))
        self.table.setItem(row, 0, item)
        width = QDoubleSpinBox()
        width.setRange(1, 200)
        width.setValue(width_cm or natural)
        width.valueChanged.connect(lambda value: self.warn_width(width, natural, value))
        self.table.setCellWidget(row, 1, width)
        count = QSpinBox()
        count.setRange(1, 500)
        count.setValue(copies)
        self.table.setCellWidget(row, 2, count)

    def warn_width(self, widget, natural, value):
        changed = abs(value / natural - 1) > .01
        widget.setStyleSheet('background:#9A3412; color:white;' if changed else '')
        self.summary.setText(f'Ese archivo está hecho para {natural:.2f} cm. A otro ancho se deforma la trama; '
                             'mejor prepáralo de nuevo en el ancho que necesitas.' if changed else '')

    def remove(self):
        if self.table.currentRow() >= 0:
            self.table.removeRow(self.table.currentRow())

    def plan(self):
        if self.table.rowCount() == 0:
            raise ValueError('Agrega al menos un diseño.')
        images, sizes, names = [], [], []
        for row in range(self.table.rowCount()):
            with Image.open(self.table.item(row, 0).data(256)) as source:
                art = sheet.trim(source)
            width = self.table.cellWidget(row, 1).value() * 10
            for _ in range(self.table.cellWidget(row, 2).value()):
                images.append(art)
                sizes.append((width, width * art.height / art.width))
                names.append(self.table.item(row, 0).text())
        sheets = sheet.pack(sizes, self.width.value() * 10, self.gap.value(), self.length.value() * 10)
        return images, sizes, names, sheets

    def calculate(self):
        try:
            images, sizes, names, sheets = self.plan()
        except Exception as error:
            QMessageBox.warning(self, 'No se puede calcular', str(error))
            return None
        total, each, sale = sheet.costs(sheets, sizes, self.price.value(), self.margin.value())
        meters = sum(s['length'] for s in sheets) / 1000
        lines = [f'<b>{len(sheets)} hoja(s) · {meters:.2f} m de film · costo {money(total)}</b>']
        seen = set()
        for name, size, cost, price in zip(names, sizes, each, sale):
            key = (name, size)
            if key not in seen:
                seen.add(key)
                lines.append(f'{name} ({size[0] / 10:.0f} cm): film {money(cost)} c/u · precio sugerido {money(price)}')
        lines.append('El precio sugerido solo suma el film y tu margen: no incluye camiseta ni estampado.')
        self.summary.setText('<br>'.join(lines))
        return images, sheets

    def export(self):
        result = self.calculate()
        if result is None:
            return
        folder = QFileDialog.getExistingDirectory(self, 'Carpeta para guardar la hoja')
        if not folder:
            return
        try:
            images, sheets = result
            for number, current in enumerate(sheets, 1):
                canvas = sheet.render(current, images, self.width.value() * 10, self.mirror.isChecked())
                canvas.save(Path(folder) / f'hoja_{number}.png', dpi=(sheet.DPI, sheet.DPI))
        except Exception as error:
            QMessageBox.warning(self, 'No se pudo exportar', str(error))
            return
        QMessageBox.information(self, 'Listo', f'Se guardaron {len(sheets)} hoja(s) en {folder}')
