import os

from qgis.PyQt.QtGui import QIcon

try:  # Qt6
    from qgis.PyQt.QtGui import QAction
except ImportError:  # Qt5
    from qgis.PyQt.QtWidgets import QAction

from qgis.PyQt.QtWidgets import QMenu

ICON = os.path.join(os.path.dirname(__file__), "icon.png")
NAME = "FigureOne"


class FigureOnePlugin:
    """Button in its own toolbar, own menu in the menu bar and entry in the
    Plugins menu."""

    def __init__(self, iface):
        self.iface = iface
        self.action = self.dialog = self.toolbar = self.menu = None

    def initGui(self):  # noqa: N802
        win = self.iface.mainWindow()
        self.action = QAction(QIcon(ICON), "FigureOne - Study Area Maps",
                              win)
        self.action.setObjectName("figureone_open")
        self.action.setToolTip("FigureOne: mapa de la zona de estudio para "
                               "tu paper / study area map for your paper")
        self.action.triggered.connect(lambda *_: self.run())
        self.toolbar = self.iface.addToolBar(NAME)
        if self.toolbar is not None:
            self.toolbar.setObjectName("FigureOneToolbar")
            self.toolbar.addAction(self.action)
        self.iface.addPluginToMenu("&" + NAME, self.action)
        self.menu = QMenu("&" + NAME, win)
        self.menu.setObjectName("FigureOneMenu")
        self.menu.addAction(self.action)
        bar = win.menuBar()
        before = self.iface.firstRightStandardMenu()
        if before is not None:
            bar.insertMenu(before.menuAction(), self.menu)
        else:
            bar.addMenu(self.menu)

    def unload(self):
        if self.dialog is not None:
            self.dialog.cleanup()
            self.dialog.close()
            self.dialog.deleteLater()
            self.dialog = None
        if self.action is not None:
            self.iface.removePluginMenu("&" + NAME, self.action)
        for w in (self.menu, self.toolbar):
            if w is not None:
                w.deleteLater()
        self.menu = self.toolbar = self.action = None

    def run(self):
        from .gui.main_dialog import FigureDialog
        if self.dialog is None:
            self.dialog = FigureDialog(self.iface, self.iface.mainWindow())
            self.dialog.setWindowIcon(QIcon(ICON))
        self.dialog.show()
        self.dialog.raise_()
        self.dialog.activateWindow()
