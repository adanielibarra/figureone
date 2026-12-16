"""The window: options in tabs on the left, the figure on the right and all
the buttons always in view."""

import glob
import html
import json
import math
import os
import re
from contextlib import contextmanager

from qgis.core import (QgsApplication, QgsCoordinateReferenceSystem,
                       QgsLayoutExporter, QgsMapLayerProxyModel,
                       QgsProject, QgsRasterLayer, QgsSettings, QgsVectorLayer)
from qgis.gui import QgsMapLayerComboBox, QgsProjectionSelectionWidget
from qgis.PyQt.QtCore import QEvent, QPointF, QRectF, QSize, Qt, QTimer
from qgis.PyQt.QtGui import (QColor, QFont, QIcon, QPainter, QPen,
                             QPixmap)
from qgis.PyQt.QtWidgets import (QApplication, QCheckBox, QComboBox, QDialog,
                                 QDoubleSpinBox, QFileDialog, QFontComboBox,
                                 QFormLayout, QFrame, QGridLayout,
                                 QHBoxLayout, QLabel, QLineEdit, QListWidget,
                                 QListWidgetItem, QProgressBar, QPushButton,
                                 QScrollArea, QSizePolicy, QSlider, QSpinBox,
                                 QSplitter, QStackedWidget, QTabWidget,
                                 QToolButton, QVBoxLayout, QWidget)

from ..core import figure, geo, i18n, task, world
from ..core.compat import qenum
from ..core.export import export
from ..core.i18n import tr
from .cover import Cover
from .tips_tab import TipsTab
from .translatable import Translatable


STAR = ' <span style="color: #c0392b;"><b>*</b></span>'


class WaitBox(QFrame):
    """"Please wait", with the coati, over the large panel while something
    is going on."""

    def __init__(self, parent):
        super().__init__(parent)
        self.setObjectName("waitBox")
        self.setStyleSheet(
            "#waitBox { background: #12355b; border: 2px solid #ffffff; "
            "border-radius: 12px; } QLabel { color: #ffffff; "
            "background: transparent; }")
        row = QHBoxLayout(self)
        row.setContentsMargins(22, 16, 30, 16)
        row.setSpacing(18)
        pic = QLabel()
        pic.setPixmap(QPixmap(os.path.join(figure.HERE, "icon.png")).scaled(
            110, 110, Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation))
        row.addWidget(pic)
        self.text = QLabel()
        self.text.setTextFormat(Qt.TextFormat.RichText)
        row.addWidget(self.text)
        parent.installEventFilter(self)
        self.hide()

    def start(self, key):
        self.text.setText(
            '<p style="font-size: 17pt; font-weight: 600;">%s</p><p>%s</p>'
            % (html.escape(tr("wt.wait")), html.escape(tr(key))))
        self.layout().activate()
        self.adjustSize()
        self._centre()
        self.show()
        self.raise_()
        self.repaint()  # now: the work that follows blocks the window

    def _centre(self):
        box = self.parentWidget().rect()
        self.move((box.width() - self.width()) // 2,
                  (box.height() - self.height()) // 2)

    def eventFilter(self, _obj, event):  # noqa: N802
        if event.type() == QEvent.Type.Resize:
            self._centre()
        return False


def thumbnail(name, width=92, height=66):
    """Small drawing of a format, with its real proportions."""
    aspect = {"long": 2.3, "wide": 0.42}.get(name, 1.0)
    o = dict(figure.DEFAULTS, template=name, coords="none",
             width=90 if name in ("vertical", "inset") else 190)
    w, h, panels = figure.arrange(o, aspect)
    pm = QPixmap(width * 2, height * 2)
    pm.setDevicePixelRatio(2)
    pm.fill(Qt.GlobalColor.transparent)
    k = min((width - 6) / w, (height - 6) / h)
    x0, y0 = (width - w * k) / 2, (height - h * k) / 2
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.fillRect(QRectF(x0 - 2, y0 - 2, w * k + 4, h * k + 4),
               QColor("#ffffff"))
    for q in panels:
        box = QRectF(x0 + q.x * k, y0 + q.y * k, q.w * k, q.h * k)
        p.setPen(QPen(QColor("#4d4d4d"), 0.8))
        if q.kind == "globe":
            p.setBrush(QColor("#7fb4d8"))
            p.drawEllipse(box)
        elif q.kind == "study":
            p.setBrush(QColor("#e3eef5"))
            p.drawRect(box)
            p.setPen(QPen(QColor("#c8102e"), 1.6))
            p.setBrush(Qt.BrushStyle.NoBrush)
            m = min(box.width(), box.height()) * 0.2
            p.drawRect(box.adjusted(m, m, -m, -m))
        else:
            p.setBrush(QColor("#8da5bf" if q.kind == "region"
                              else "#d5cfbf"))
            p.drawRect(box)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#c8102e"))
            p.drawEllipse(QPointF(box.center()), 1.6, 1.6)
    p.end()
    return QIcon(pm)


class FormatPicker(QWidget):
    """The formats as drawings to click on."""

    def __init__(self):
        super().__init__()
        self.buttons, self.slots, self.suited = {}, [], None
        g = QGridLayout(self)
        g.setContentsMargins(0, 0, 0, 0)
        g.setSpacing(4)
        for i in range(4):
            g.setColumnStretch(i, 1)
        for i, name in enumerate(figure.TEMPLATES):
            b = QToolButton()
            b.setCheckable(True)
            b.setAutoExclusive(True)
            b.setIcon(thumbnail(name))
            b.setIconSize(QSize(92, 66))
            b.setToolButtonStyle(
                Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
            b.setSizePolicy(QSizePolicy.Policy.Ignored,
                            QSizePolicy.Policy.Fixed)
            b.setMinimumWidth(96)
            b.setStyleSheet(
                "QToolButton { border: 1px solid #b5b5b5; padding: 3px 1px; "
                "font-size: 8pt; "
                "border-radius: 5px; } QToolButton:checked { border: 2px "
                "solid #1f6fb2; background: #dcebf7; color: #12355b; }")
            b.clicked.connect(lambda *_, n=name: self._clicked(n))
            g.addWidget(b, i // 4, i % 4)
            self.buttons[name] = b
        self.set("classic")
        self.retranslate()

    def _clicked(self, name):
        for f in self.slots:
            f(name)

    def set(self, name):
        self.buttons[name].setChecked(True)

    def get(self):
        return next(n for n, b in self.buttons.items() if b.isChecked())

    def suggest(self, name):
        self.suited = name
        self.retranslate()

    def retranslate(self):
        for n, b in self.buttons.items():
            b.setText(("★ " if n == self.suited else "") + tr("tp." + n))
            b.setToolTip(tr("tt." + n))


class Preview(QLabel):
    """The figure, as large as it fits, on grey."""

    def __init__(self):
        super().__init__()
        self.pix = None
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setWordWrap(True)
        self.setMinimumSize(360, 300)
        self.setSizePolicy(QSizePolicy.Policy.Expanding,
                           QSizePolicy.Policy.Expanding)
        self.setStyleSheet("background: #8f959b; color: #ffffff; "
                           "padding: 10px;")

    def show_image(self, image):
        self.pix = QPixmap.fromImage(image)
        self._fit()

    def _fit(self):
        if self.pix is not None:
            self.setPixmap(self.pix.scaled(
                self.size() - QSize(24, 24),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation))

    def resizeEvent(self, ev):  # noqa: N802
        super().resizeEvent(ev)
        self._fit()


class FigureDialog(QDialog, Translatable):
    def __init__(self, iface, parent=None):
        i18n.set_lang(i18n.default_lang())
        super().__init__(parent)
        self.iface = iface
        self.setWindowTitle("FigureOne - Study Area Maps")
        self.setWindowFlags(self.windowFlags()
                            | Qt.WindowType.WindowMaximizeButtonHint)
        self.resize(1260, 800)
        self.p = self.task = self.layout_ = None
        self.got, self.got_key, self.keep = {}, None, []
        self.format_fixed = self.legend_fixed = False
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(500)
        self.timer.timeout.connect(lambda: self.create(auto=True))

        self.tabs = QTabWidget()
        self.tabs.setMinimumWidth(500)
        self.tabs.setStyleSheet("QTabBar::tab { padding: 5px 6px; }")
        self._area_tab()
        self._figure_tab()
        self._layers_tab()
        self._north_tab()
        self._style_tab()
        self.tips = TipsTab()
        self.tabs.addTab(self.tips, "")
        self._t(lambda t: self.tabs.setTabText(5, t), "tab.tips")
        self.lang = QComboBox()
        for code, name in i18n.LANGS.items():
            self.lang.addItem(name, code)
        self.lang.setCurrentIndex(self.lang.findData(i18n.lang()))
        self.lang.currentIndexChanged.connect(self._language)

        split = QSplitter(Qt.Orientation.Horizontal)
        left = QWidget()
        lv = QVBoxLayout(left)
        lv.setContentsMargins(0, 0, 0, 0)
        lv.addWidget(self.tabs, 1)
        row = QHBoxLayout()
        row.addWidget(QLabel("Idioma / Language"))
        row.addWidget(self.lang)
        row.addStretch(1)
        lab = QLabel()
        lab.setTextFormat(Qt.TextFormat.RichText)
        self._t(lambda t, lab=lab: lab.setText(
            STAR + " " + html.escape(t)), "ui.required")
        row.addWidget(lab)
        row.addStretch(1)
        self.btn_cover = QPushButton(QIcon(os.path.join(
            os.path.dirname(os.path.dirname(__file__)), "icon.png")), "")
        self.btn_cover.setCheckable(True)
        self.btn_cover.setAutoDefault(False)
        self.btn_cover.setChecked(True)
        self._t(self.btn_cover.setText, "bt.cover")
        self.btn_cover.toggled.connect(self._cover)
        row.addWidget(self.btn_cover)
        lv.addLayout(row)
        split.addWidget(left)
        split.addWidget(self._right())
        split.setStretchFactor(1, 1)
        split.setSizes([510, 760])
        outer = QVBoxLayout(self)
        outer.setContentsMargins(8, 8, 8, 8)
        outer.addWidget(split)
        self._load()
        self._sync()
        self._watch()

    # ------------------------------------------------------------- tabs

    def _page(self, key):
        page = QWidget()
        form = QFormLayout(page)
        form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapAllRows)
        form.setVerticalSpacing(7)
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        sc.setFrameShape(QFrame.Shape.NoFrame)
        sc.setWidget(page)
        n = self.tabs.addTab(sc, "")
        self._t(lambda t: self.tabs.setTabText(n, t), key)
        return form

    def _star(self, lab, key):
        """Text with a red asterisk: required."""
        lab.setTextFormat(Qt.TextFormat.RichText)
        self._t(lambda t: lab.setText(html.escape(t) + STAR), key)

    def _row(self, form, key, widget, required=False):
        lab = QLabel()
        if required:
            self._star(lab, key)
        else:
            self._t(lab.setText, key)
        form.addRow(lab, widget)
        return lab

    def _check(self, key, on=True):
        w = QCheckBox()
        w.setChecked(on)
        self._t(w.setText, key)
        return w

    def _combo(self, prefix, codes):
        """Combo box whose items follow the language."""
        w = QComboBox()
        w.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        w.setMinimumContentsLength(20)
        for n, code in enumerate(codes):
            key = prefix + (code or "none")
            w.addItem(tr(key), code)
            self._t(lambda t, n=n, w=w: w.setItemText(n, t), key)
        return w

    def _hint(self, form, key):
        lab = QLabel()
        lab.setWordWrap(True)
        lab.setStyleSheet("color: gray;")
        self._t(lab.setText, key)
        form.addRow(lab)

    def _area_tab(self):
        f = self._page("tab.study")
        self.layer = QgsMapLayerComboBox()
        F = getattr(QgsMapLayerProxyModel, "Filter", QgsMapLayerProxyModel)
        self.layer.setFilters(F.HasGeometry | F.RasterLayer)
        if hasattr(self.layer, "setExcludedProviders"):
            self.layer.setExcludedProviders(["wms", "wcs"])
        self.layer.setAllowEmptyLayer(True)
        self._t(lambda t: self.layer.setAllowEmptyLayer(True, t), "st.none")
        self._row(f, "st.layer", self.layer, required=True)
        self.selected = self._check("st.selected", False)
        f.addRow(self.selected)
        self.study_name = QLineEdit()
        self._t(self.study_name.setPlaceholderText, "st.name_ph")
        self._row(f, "st.name", self.study_name)
        self.country = QComboBox()
        self.country.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.country.setMinimumContentsLength(20)
        self._fill_countries()
        self._row(f, "st.country", self.country)
        self.margin = QSpinBox()
        self.margin.setRange(0, 200)
        self.margin.setValue(15)
        self.margin.setSuffix(" %")
        self._row(f, "st.margin", self.margin)
        self.country_margin = QSpinBox()
        self.country_margin.setRange(0, 100)
        self.country_margin.setValue(15)
        self.country_margin.setSuffix(" %")
        self._row(f, "st.country_margin", self.country_margin)
        self.crs = QgsProjectionSelectionWidget()
        opt = qenum(QgsProjectionSelectionWidget, "CrsOption", "CrsNotSet")
        self.crs.setOptionVisible(opt, True)
        self._t(self.crs.setNotSetText, "st.crs_auto")
        self.crs.setCrs(QgsCoordinateReferenceSystem())
        self._row(f, "st.crs", self.crs)
        self._hint(f, "st.hint")

    def _fill_countries(self, name=None):
        code = self.country.currentData() or ""
        self.country.blockSignals(True)
        self.country.clear()
        self.country.addItem(tr("st.auto_is", name) if name
                             else tr("st.auto"), "")
        for text, c in world.countries(i18n.lang()):
            self.country.addItem(text, c)
        self.country.setCurrentIndex(max(0, self.country.findData(code)))
        self.country.blockSignals(False)

    def _figure_tab(self):
        f = self._page("tab.figure")
        self.template = FormatPicker()
        self.template.slots.append(self._format_chosen)
        self._row(f, "fg.template", self.template, required=True)
        self.suits = QLabel()
        self.suits.setWordWrap(True)
        self.suits.setStyleSheet("color: gray;")
        self.suits.setVisible(False)
        f.addRow(self.suits)
        self.corner = self._combo("cn.", ("tr", "tl", "br", "bl"))
        self.corner_label = self._row(f, "fg.corner", self.corner)
        self.width_ = self._combo("wd.", [k for k, _ in figure.WIDTHS])
        self.width_.setCurrentIndex(self.width_.findData("elsevier2"))
        self.width_mm = QDoubleSpinBox()
        self.width_mm.setRange(60, 400)
        self.width_mm.setDecimals(0)
        self.width_mm.setValue(170)
        self.width_mm.setSuffix(" mm")
        box = QWidget()
        h = QHBoxLayout(box)
        h.setContentsMargins(0, 0, 0, 0)
        h.addWidget(self.width_, 1)
        h.addWidget(self.width_mm)
        self._row(f, "fg.width", box, required=True)
        self.height_mm = QDoubleSpinBox()
        self.height_mm.setRange(39, 400)
        self.height_mm.setDecimals(0)
        self.height_mm.setSuffix(" mm")
        self._t(self.height_mm.setSpecialValueText, "fg.auto")
        self._row(f, "fg.height", self.height_mm)
        self.letters = QComboBox()
        for t in ("(a)", "a", "(A)", "A"):
            self.letters.addItem(t, t)
        self._row(f, "fg.letters", self.letters)
        self.letter_order = self._combo("lo.", ("wide", "close", "own"))
        self._row(f, "lo.title", self.letter_order)
        self.own_box = QWidget()
        g = QGridLayout(self.own_box)
        g.setContentsMargins(0, 0, 0, 0)
        self.own_letters = {}
        for i, (kind, text) in enumerate(zip(
                ("globe", "country", "region", "study"), "abcd")):
            lab = QLabel()
            self._t(lab.setText, "pn." + kind)
            edit = QLineEdit(text)
            edit.setMaxLength(12)
            self.own_letters[kind] = edit
            g.addWidget(lab, 0, i)
            g.addWidget(edit, 1, i)
        hint = QLabel()
        hint.setWordWrap(True)
        hint.setStyleSheet("color: gray;")
        self._t(hint.setText, "lo.hint")
        g.addWidget(hint, 2, 0, 1, 4)
        f.addRow(self.own_box)
        self.coords = self._combo("co.", ("all", "main", "none"))
        self._row(f, "fg.coords", self.coords)
        self.figure_lang = QComboBox()
        for code, name in (("en", "English"), ("es", "Español")):
            self.figure_lang.addItem(name, code)
        self._row(f, "fg.lang", self.figure_lang)
        self.scalebars = self._check("fg.scale")
        self.locator_scales = self._check("fg.locator_scales", False)
        self.north = self._check("fg.north")
        self.legend = self._check("fg.legend", False)
        self.legend.clicked.connect(self._legend_chosen)
        self.names = self._check("fg.names")
        self.show_letters = self._check("fg.show_letters")
        box = QWidget()
        v = QVBoxLayout(box)
        v.setContentsMargins(0, 0, 0, 0)
        for w in (self.north, self.scalebars, self.locator_scales,
                  self.legend, self.show_letters, self.names):
            v.addWidget(w)
        self._row(f, "fg.show", box)

    def _layers_tab(self):
        f = self._page("tab.layers")
        self.base = self._combo("bs.", ("osm", "sat", "ne"))
        self._row(f, "ly.base", self.base)
        self.lakes = self._check("ly.lakes")
        f.addRow(self.lakes)
        self.admin = self._combo("ad.", ("", "ADM1", "ADM2", "ADM3",
                                         "ADM4"))
        self._row(f, "ly.admin", self.admin)
        self.extra = self._check("ly.extra", False)
        f.addRow(self.extra)
        self._hint(f, "ly.hint")

    def _north_tab(self):
        f = self._page("tab.north")
        self.north_list = QListWidget()
        w = self.north_list
        w.setViewMode(QListWidget.ViewMode.IconMode)
        w.setResizeMode(QListWidget.ResizeMode.Adjust)
        w.setMovement(QListWidget.Movement.Static)
        w.setIconSize(QSize(48, 48))
        w.setGridSize(QSize(62, 60))
        w.setMinimumHeight(260)
        w.setStyleSheet("QListWidget { background: #ffffff; } "
                        "QListWidget::item:selected { background: #bcd9f0; "
                        "border: 2px solid #1f6fb2; }")
        own = sorted(glob.glob(os.path.join(figure.HERE, "north", "*.svg")))
        qgis = {}
        for folder in QgsApplication.svgPaths():
            for path in glob.glob(os.path.join(folder, "arrows",
                                               "NorthArrow_*.svg")):
                qgis.setdefault(os.path.basename(path), path)
        for path in own + [qgis[k] for k in sorted(qgis)]:
            self._add_north(path)
        w.setCurrentRow(0)
        self._row(f, "no.arrow", w)
        self.btn_svg = self._button("no.own", self._own_north)
        f.addRow(self.btn_svg)
        self.north_size = QDoubleSpinBox()
        self.north_size.setRange(4, 40)
        self.north_size.setDecimals(0)
        self.north_size.setValue(9)
        self.north_size.setSuffix(" mm")
        self._row(f, "no.size", self.north_size)
        spots = ("auto",) + figure.SPOTS
        self.north_spot = self._combo("cn.", spots)
        self._row(f, "no.spot", self.north_spot)
        self.scale_spot = self._combo("cn.", spots)
        self._row(f, "sc.spot", self.scale_spot)
        self.legend_spot = self._combo("cn.", spots)
        self._row(f, "le.spot", self.legend_spot)
        self.letter_spot = self._combo("cn.", figure.SPOTS)
        self._row(f, "lp.spot", self.letter_spot)
        self.backing = self._combo("bk.", tuple(figure.BACKINGS))
        self._row(f, "bk.title", self.backing)
        self._hint(f, "no.hint")

    def _add_north(self, path):
        # through QGIS: its own arrows have colours that Qt cannot read
        image = QgsApplication.svgCache().svgAsImage(
            path, 96, QColor("#000000"), QColor("#000000"), 1, 1)[0]
        item = QListWidgetItem(QIcon(QPixmap.fromImage(image)), "")
        item.setData(Qt.ItemDataRole.UserRole, path)
        item.setToolTip(os.path.basename(path))
        self.north_list.addItem(item)
        return item

    def _own_north(self):
        path, _ = QFileDialog.getOpenFileName(self, tr("no.own"), "",
                                              "SVG (*.svg)")
        if path:
            self.north_list.setCurrentItem(self._add_north(path))
            self.north_list.scrollToItem(self.north_list.currentItem())

    def _north_path(self):
        item = self.north_list.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item else ""

    def _set_north(self, name):
        for i in range(self.north_list.count()):
            item = self.north_list.item(i)
            if os.path.basename(item.data(
                    Qt.ItemDataRole.UserRole)) == name:
                self.north_list.setCurrentItem(item)

    def _style_tab(self):
        f = self._page("tab.style")
        self.palette_ = self._combo("pl.", tuple(figure.PALETTES))
        self._row(f, "sy.palette", self.palette_)
        self.study_style = self._combo("ss.", ("figure", "own"))
        self._row(f, "sy.study", self.study_style)
        self.font_ = QFontComboBox()
        self.font_.setCurrentFont(QFont("Arial"))
        self._row(f, "sy.font", self.font_)
        self.size_ = QDoubleSpinBox()
        self.size_.setRange(6, 14)
        self.size_.setSingleStep(0.5)
        self.size_.setDecimals(1)
        self.size_.setValue(7)
        self.size_.setSuffix(" pt")
        self._row(f, "sy.size", self.size_)
        self._hint(f, "sy.hint")

    def _right(self):
        box = QWidget()
        v = QVBoxLayout(box)
        v.setContentsMargins(0, 0, 0, 0)
        self.preview = Preview()
        self.cover = Cover()
        self.stack = QStackedWidget()
        self.stack.addWidget(self.cover)
        self.stack.addWidget(self.preview)
        v.addWidget(self.stack, 1)
        self.wait = WaitBox(self.stack)
        v.addLayout(self._turn_row())
        self.message = QLabel()
        self.message.setWordWrap(True)
        self.message.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse)
        v.addWidget(self.message)
        self.progress = QProgressBar()
        self.progress.setRange(0, 0)
        self.progress.setVisible(False)
        v.addWidget(self.progress)
        row = QHBoxLayout()
        self.btn_create = self._button("bt.create", self.create)
        self.btn_create.setDefault(True)
        self.btn_create.setStyleSheet("font-weight: bold; padding: 7px 18px;")
        self.btn_cancel = self._button("bt.cancel", self.cancel)
        self.btn_cancel.setVisible(False)
        self.btn_open = self._button("bt.open", self.open_layout)
        self.btn_sources = self._button("bt.sources", self.copy_sources)
        for b in (self.btn_create, self.btn_cancel, self.btn_open,
                  self.btn_sources):
            row.addWidget(b)
        row.addStretch(1)
        v.addLayout(row)
        row = QHBoxLayout()
        lab = QLabel()
        self._star(lab, "bt.formats")
        row.addWidget(lab)
        self.formats = {}
        for code, text, on in (("tif", "TIFF", True), ("png", "PNG", False),
                               ("pdf", "PDF", True), ("svg", "SVG", False)):
            w = QCheckBox(text)
            w.setChecked(on)
            self.formats[code] = w
            row.addWidget(w)
        self.dpi = QComboBox()
        for n in (300, 600, 1000):
            self.dpi.addItem("%d dpi" % n, n)
        row.addWidget(self.dpi)
        self.btn_export = self._button("bt.export", self.export_files)
        row.addWidget(self.btn_export)
        row.addStretch(1)
        v.addLayout(row)
        self._ready(False)
        return box

    def _turn_row(self):
        """Tool to turn the main map, always in view under the figure."""
        row = QHBoxLayout()
        lab = QLabel()
        self._t(lab.setText, "rt.title")
        row.addWidget(lab)
        self.turn = QDoubleSpinBox()
        self.turn.setRange(-180, 180)
        self.turn.setWrapping(True)
        self.turn.setDecimals(1)
        self.turn.setSuffix("°")
        self.turn_slider = QSlider(Qt.Orientation.Horizontal)
        self.turn_slider.setRange(-180, 180)
        self.turn_slider.setTickInterval(45)
        self.turn_slider.setTickPosition(QSlider.TickPosition.TicksBelow)
        self.turn_slider.setMinimumWidth(80)
        self.turn_slider.valueChanged.connect(self.turn.setValue)
        self.turn.valueChanged.connect(self._turned)
        sides = []
        for text, key, step in (("↺", "rt.left", -5), ("↻", "rt.right", 5)):
            b = QToolButton()
            b.setText(text)
            b.setStyleSheet("font-size: 13pt;")
            b.setAutoRepeat(True)
            self._t(b.setToolTip, key)
            b.clicked.connect(lambda *_, d=step: self.turn.setValue(
                (self.turn.value() + d + 180) % 360 - 180))
            sides.append(b)
        row.addWidget(sides[0])
        row.addWidget(self.turn_slider, 1)
        row.addWidget(sides[1])
        row.addWidget(self.turn)
        self.btn_align = self._button("rt.align", self.align)
        self._t(self.btn_align.setToolTip, "rt.align_tip")
        row.addWidget(self.btn_align)
        row.addWidget(self._button("rt.north",
                                   lambda: self.turn.setValue(0)))
        return row

    def _turned(self, value):
        self.turn_slider.blockSignals(True)
        self.turn_slider.setValue(round(value))
        self.turn_slider.blockSignals(False)

    def align(self):
        try:
            angle = figure.align_angle(self.options())
        except Exception as e:
            self._error(e)
            return
        if abs(angle - self.turn.value()) < 0.05:
            self.say(tr("rt.none"))
        self.turn.setValue(angle)
        if self.p is None:
            self.create()

    def _button(self, key, slot):
        b = QPushButton()
        b.setAutoDefault(False)
        self._t(b.setText, key)
        b.clicked.connect(lambda *_: slot())
        return b

    def _ready(self, on):
        for b in (self.btn_open, self.btn_sources, self.btn_export):
            b.setEnabled(on)

    # ----------------------------------------------------------- options

    def _saved(self):
        """Options kept between sessions: name -> (getter, setter)."""
        out = {}
        for k in ("corner", "width_", "letters", "letter_order", "coords",
                  "figure_lang",
                  "base", "palette_", "study_style", "dpi", "north_spot",
                  "scale_spot", "legend_spot", "letter_spot", "backing"):
            w = getattr(self, k)
            out[k] = (w.currentData, lambda v, w=w: w.setCurrentIndex(
                max(0, w.findData(v))))
        for k in ("scalebars", "locator_scales", "north", "names", "lakes",
                  "show_letters"):
            w = getattr(self, k)
            out[k] = (w.isChecked, lambda v, w=w: w.setChecked(bool(v)))
        for k in ("margin", "country_margin", "width_mm", "height_mm",
                  "size_", "north_size"):
            w = getattr(self, k)
            out[k] = (w.value, lambda v, w=w: w.setValue(v))
        out["font"] = (lambda: self.font_.currentFont().family(),
                       lambda v: self.font_.setCurrentFont(QFont(v)))
        out["north_file"] = (lambda: os.path.basename(self._north_path()),
                             self._set_north)
        return out

    def _load(self):
        try:
            data = json.loads(QgsSettings().value("FigureOne/options", "{}"))
            for k, (_, put) in self._saved().items():
                if k in data:
                    put(data[k])
            if data.get("letters") == "none":  # version 0.3.1 and older
                self.show_letters.setChecked(False)
        except (ValueError, TypeError):
            pass

    def _store(self):
        QgsSettings().setValue("FigureOne/options", json.dumps(
            {k: get() for k, (get, _) in self._saved().items()}))

    def _watch(self):
        """Any change redraws the figure, once there is one."""
        def changed(*_):
            self._sync()
            if self.p is not None:
                self.timer.start()
        self._changed = changed
        for w in (self.north_spot, self.scale_spot, self.legend_spot,
                  self.letter_spot, self.backing,
                  self.corner, self.width_, self.letters,
                  self.letter_order,
                  self.coords, self.figure_lang, self.base, self.admin,
                  self.palette_, self.study_style, self.country):
            w.currentIndexChanged.connect(changed)
        self.north_list.currentItemChanged.connect(changed)
        for w in (self.scalebars, self.locator_scales, self.north,
                  self.legend, self.names, self.show_letters,
                  self.lakes, self.extra, self.selected):
            w.toggled.connect(changed)
        for w in (self.margin, self.country_margin, self.width_mm,
                  self.height_mm, self.size_, self.north_size, self.turn):
            w.valueChanged.connect(changed)
        self.font_.currentFontChanged.connect(changed)
        self.study_name.textChanged.connect(changed)
        for w in self.own_letters.values():
            w.textChanged.connect(changed)
        self.crs.crsChanged.connect(changed)
        self.layer.layerChanged.connect(self._layer_chosen)
        self.layer.layerChanged.connect(changed)
        self.study_style.currentIndexChanged.connect(self._auto_legend)
        self.extra.toggled.connect(self._auto_legend)
        self._layer_chosen()

    def _layer_chosen(self, *_):
        """Marks the format that suits the shape of the area. It is also
        selected, unless the user has already chosen one."""
        layer, name = self.layer.currentLayer(), None
        self.turn.setValue(0)  # the turn belongs to each area
        if layer is not None and layer.crs().isValid():
            box = geo.rect_to(layer.extent(), layer.crs(), geo.WGS84)
            if not box.isNull() and max(box.width(), box.height()) > 0:
                wide = box.width() * math.cos(math.radians(
                    max(-85, min(85, box.center().y()))))
                name = figure.suggest(box.height() / max(wide, 1e-9))
        self.template.suggest(name)
        if name and not self.format_fixed:
            self.template.set(name)
        self._show_suited()
        self._auto_legend()
        self._sync()

    def _show_suited(self):
        name = self.template.suited
        self.suits.setVisible(name is not None)
        if name:
            self.suits.setText(tr("fg.suits", tr("tp." + name)))

    def _format_chosen(self, name):
        self.format_fixed = True
        one = ("elsevier1", "nature1")
        size = self.width_.currentData()
        if name == "vertical" and size in ("elsevier2", "nature2"):
            self.width_.setCurrentIndex(self.width_.findData(
                "elsevier1" if size == "elsevier2" else "nature1"))
        elif name not in ("vertical", "inset") and size in one:
            self.width_.setCurrentIndex(self.width_.findData(
                "elsevier2" if size == "elsevier1" else "nature2"))
        self._changed()

    def _legend_chosen(self, *_):
        self.legend_fixed = True

    def _auto_legend(self, *_):
        if not self.legend_fixed:
            self.legend.setChecked(figure.wants_legend(
                self.layer.currentLayer(), self.study_style.currentData(),
                self.extra.isChecked()))

    def _cover(self, on):
        self.stack.setCurrentIndex(0 if on or self.preview.pix is None
                                   else 1)

    def _sync(self):
        inset = self.template.get() == "inset"
        self.height_mm.setEnabled(
            self.template.get() not in figure.SQUARES)
        self.locator_scales.setEnabled(self.scalebars.isChecked()
                                       and not inset)
        self.corner.setVisible(inset)
        self.corner_label.setVisible(inset)
        on = self.show_letters.isChecked()
        own = self.letter_order.currentData() == "own"
        for w in (self.letters, self.letter_order, self.letter_spot):
            w.setEnabled(on)
        self.own_box.setVisible(on and own)
        for k, w in self.own_letters.items():
            w.setEnabled(k == "study"
                         or k in figure.TEMPLATES[self.template.get()])
        self.width_mm.setVisible(self.width_.currentData() == "custom")
        self.selected.setEnabled(isinstance(self.layer.currentLayer(),
                                            QgsVectorLayer))

    def options(self):
        canvas = self.iface.mapCanvas()
        view = None
        if not canvas.extent().isEmpty():
            view = (canvas.extent(), canvas.mapSettings().destinationCrs())
        width = dict(figure.WIDTHS)[self.width_.currentData()]
        tall = self.height_mm.value()
        base = self.base.currentData()
        layer = self.layer.currentLayer()
        extra = ()
        if self.extra.isChecked():
            extra = tuple(x for x in canvas.layers() if x is not layer
                          and isinstance(x, (QgsVectorLayer,
                                             QgsRasterLayer)))
        return dict(
            layer=layer, canvas=view,
            only_selected=self.selected.isChecked(),
            country=self.country.currentData() or "",
            template=self.template.get(),
            width=width or self.width_mm.value(),
            height=0.0 if tall <= self.height_mm.minimum() else tall,
            margin=self.margin.value() / 100,
            rotation=self.turn.value(),
            country_margin=self.country_margin.value() / 100,
            inset_corner=self.corner.currentData(),
            north_file=self._north_path(),
            north_size=self.north_size.value(),
            north_spot=self.north_spot.currentData(),
            scale_spot=self.scale_spot.currentData(),
            legend_spot=self.legend_spot.currentData(),
            letter_spot=self.letter_spot.currentData(),
            backing=self.backing.currentData(),
            locator_scales=self.locator_scales.isChecked(),
            font=self.font_.currentFont().family(), size=self.size_.value(),
            letters=(self.letters.currentData()
                     if self.show_letters.isChecked() else "none"),
            letter_order=self.letter_order.currentData(),
            own_letters={k: w.text() for k, w in self.own_letters.items()},
            coords=self.coords.currentData(),
            scalebars=self.scalebars.isChecked(),
            north=self.north.isChecked(), legend=self.legend.isChecked(),
            names=self.names.isChecked(),
            study_name=self.study_name.text().strip(),
            lang=self.figure_lang.currentData(),
            palette=self.palette_.currentData(),
            base="sat" if base == "sat" else "vector",
            coast="osm" if base == "osm" else "ne",
            lakes=self.lakes.isChecked(),
            admin=self.admin.currentData(),
            study_style=self.study_style.currentData(), extra_layers=extra,
            crs=self.crs.crs() if self.crs.crs().isValid() else None)

    # ------------------------------------------------------------ create

    def say(self, text, bad=False):
        self.message.setStyleSheet("color: #c0392b;" if bad else "")
        self.message.setText(text)

    def _error(self, e):
        self.say(tr(str(e)) if isinstance(e, figure.FigureError)
                 else tr("err.other", e), True)

    def _busy(self, on):
        self.progress.setVisible(on)
        self.btn_cancel.setVisible(on)
        self.btn_create.setEnabled(not on)
        if on:
            self.wait.start("ms.down")
        else:
            self.wait.hide()

    def create(self, auto=False):
        self.timer.stop()
        if self.task is not None:
            if auto:          # try again when the download ends
                self.timer.start()
            return
        try:
            p = figure.plan(self.options())
        except Exception as e:
            self._error(e)
            return
        self._store()
        self._fill_countries(p["country"][i18n.lang()]
                             if not p["o"]["country"] else None)
        key = task.needs(p)
        if key is None or (key == self.got_key
                           and task.covers(self.got, p)):
            self._draw(p, self.got if key else {}, [])
        elif auto:
            self.say(tr("ms.press"))
        else:
            self._busy(True)
            self.say(tr("ms.down"))
            t = self.task = task.DownloadTask(p)
            t.taskCompleted.connect(lambda: self._downloaded(t, key))
            t.taskTerminated.connect(lambda: self._stopped(t))
            QgsApplication.taskManager().addTask(t)

    def _downloaded(self, t, key):
        if t is not self.task:
            return
        self.task = None
        self._busy(False)
        # a failed download is tried again the next time
        self.got, self.got_key = t.got, None if t.warnings else key
        self._draw(t.p, t.got, t.warnings)

    def _stopped(self, t):
        if t is self.task:
            self.task = None
            self._busy(False)
            self.say(tr("ms.canceled"))

    def cancel(self):
        if self.task is not None:
            self.task.cancel()

    @contextmanager
    def _waiting(self, key):
        self.wait.start(key)
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            yield
        finally:
            QApplication.restoreOverrideCursor()
            self.wait.hide()

    def _draw(self, p, got, warnings):
        try:
            with self._waiting("wt.draw"):
                lay, layers = figure.compose(p, got)
                px = 1500
                image = QgsLayoutExporter(lay).renderPageToImage(
                    0, QSize(px, round(px * p["h"] / p["w"])))
        except Exception as e:
            self._error(e)
            return
        self.layout_, self.keep = lay, layers
        self.p, self.drawn = p, got
        self.preview.show_image(image)
        if p["o"]["layer"] is not None:  # turned, its shape is another
            self.template.suggest(figure.suggest(p["aspect"]))
            self._show_suited()
        self.btn_cover.setChecked(False)
        self._cover(False)
        self._ready(True)
        main = next(q for q in p["panels"] if q.kind == "study")
        text = [tr("ms.ready", "%.0f" % p["w"], "%.0f" % p["h"],
                   main.crs.authid() or main.crs.description()
                   or "LAEA")]
        text += ["⚠ " + tr(*w) for w in list(p["warnings"]) + warnings]
        self.say("\n".join(text))

    # ----------------------------------------------------------- results

    def open_layout(self):
        project = QgsProject.instance()
        manager = project.layoutManager()
        folder = project.homePath()
        if not folder or not os.access(folder, os.W_OK):
            folder = os.path.join(QgsApplication.qgisSettingsDirPath(),
                                  "figureone")
            os.makedirs(folder, exist_ok=True)
        n = 1
        while (manager.layoutByName("FigureOne %d" % n) is not None
               or os.path.exists(os.path.join(
                   folder, "figureone_%d.gpkg" % n))):
            n += 1
        name = "FigureOne %d" % n
        path = os.path.join(folder, "figureone_%d.gpkg" % n)
        try:
            with self._waiting("wt.open"):
                lay, layers = figure.compose(self.p, self.drawn, path, name)
        except Exception as e:
            self._error(e)
            return
        group = project.layerTreeRoot().addGroup(name)
        for x in layers:
            project.addMapLayer(x, False)
            group.addLayer(x)
        group.setItemVisibilityChecked(False)
        group.setExpanded(False)
        manager.addLayout(lay)
        self.say(tr("ms.opened", name, path))
        self.iface.openLayoutDesigner(lay)

    def copy_sources(self):
        text = figure.sources(self.p, self.drawn)
        QApplication.clipboard().setText(text)
        self.say(tr("ms.copied", text))

    def export_files(self):
        formats = [k for k, w in self.formats.items() if w.isChecked()]
        if not formats:
            self.say(tr("err.no_format"), True)
            return
        s = QgsSettings()
        start = os.path.join(s.value("FigureOne/folder", "")
                             or QgsProject.instance().homePath()
                             or os.path.expanduser("~"), "Figure1")
        path, _ = QFileDialog.getSaveFileName(self, tr("dl.export"), start)
        if not path:
            return
        folder, name = os.path.split(path)
        name = re.sub(r"\.(tiff?|png|pdf|svg)$", "", name, flags=re.I)
        s.setValue("FigureOne/folder", folder)
        self._store()
        try:
            with self._waiting("wt.export"):
                lay, keep = figure.compose(self.p, self.drawn)
                done = export(lay, folder, name, formats,
                              self.dpi.currentData())
        except Exception as e:
            self._error(e)
            return
        self.say(tr("ms.saved", ", ".join(os.path.basename(d)
                                          for d in done)) + "\n" + folder)

    # ------------------------------------------------------------- other

    def _language(self, *_):
        code = self.lang.currentData()
        i18n.set_lang(code)
        QgsSettings().setValue("FigureOne/lang", code)
        self.retranslate()
        self.cover.retranslate()
        self.tips.retranslate()
        self.template.retranslate()
        self._show_suited()
        self.say("")
        self._fill_countries()

    def cleanup(self):
        self.timer.stop()
        if self.task is not None:
            t, self.task = self.task, None
            t.cancel()
