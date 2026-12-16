"""The cover: the credits like the titles of a film, in the large panel
until there is a figure (and whenever the globe button is pressed)."""

import html
import os

from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtGui import QPixmap
from qgis.PyQt.QtWidgets import (QFrame, QHBoxLayout, QLabel, QScrollArea,
                                 QVBoxLayout, QWidget)

from ..core.i18n import tr

HERE = os.path.dirname(os.path.dirname(__file__))
AUTHORS = ("Daniel Ibarra-Marinas",)
PLUGINS_PAGE = "https://plugins.qgis.org/plugins/user/adanielibarra/admin"
CSS = """
p { color: #e8e8e8; margin: 3px; }
.small { color: #9a9a9a; font-size: 8pt; letter-spacing: 3px; }
.name { color: #ffffff; font-size: 18pt; font-weight: 600;
        letter-spacing: 2px; }
a { color: #ffd83a; text-decoration: none; }
"""
SOURCES = (("Natural Earth", "https://www.naturalearthdata.com/"),
           ("OpenStreetMap", "https://www.openstreetmap.org/copyright"),
           ("geoBoundaries", "https://www.geoboundaries.org/"),
           ("EOxCloudless", "https://cloudless.eox.at"))


def _pic(path, height):
    lab = QLabel()
    lab.setAlignment(Qt.AlignmentFlag.AlignCenter)
    pm = QPixmap(os.path.join(HERE, *path.split("/")))
    if not pm.isNull():
        lab.setPixmap(pm.scaledToHeight(
            height, Qt.TransformationMode.SmoothTransformation))
    lab.setStyleSheet("background: transparent;")
    return lab


class Cover(QScrollArea):
    def __init__(self):
        super().__init__()
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setStyleSheet("QScrollArea, #coverPage { background: #0a0a0a; }")
        page = QWidget()
        page.setObjectName("coverPage")
        v = QVBoxLayout(page)
        v.setContentsMargins(20, 18, 20, 18)
        v.setSpacing(8)
        v.addStretch(1)
        logos = QHBoxLayout()
        logos.addStretch(1)
        logos.addWidget(_pic("logos/uat.png", 46))
        logos.addSpacing(26)
        logos.addWidget(_pic("logos/fic.png", 46))
        logos.addStretch(1)
        v.addLayout(logos)
        self.top, self.body = self._text(), self._text()
        v.addWidget(self.top)
        v.addWidget(_pic("logos/figureone_dark.png", 170))
        v.addWidget(self.body)
        v.addStretch(1)
        self.setWidget(page)
        self.retranslate()

    @staticmethod
    def _text():
        lab = QLabel()
        lab.setTextFormat(Qt.TextFormat.RichText)
        lab.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lab.setWordWrap(True)
        lab.setOpenExternalLinks(True)
        lab.setStyleSheet("background: transparent;")
        return lab

    def retranslate(self):
        e = html.escape
        self.top.setText('<style>%s</style><p class="small">%s</p>' % (
            CSS, e(tr("cr.present")).replace("\n", "<br>")))
        people = "".join('<p class="name">%s</p>'
                         % e(n.replace("-", " ").upper()) for n in AUTHORS)
        data = " &nbsp;·&nbsp; ".join('<a href="%s">%s</a>' % (u, e(n))
                                      for n, u in SOURCES)
        self.body.setText(
            '<style>%s</style><p class="small">%s</p><p>&nbsp;</p><p class="small">%s</p>%s'
            '<p>&nbsp;</p><p class="small">%s</p><p>%s</p><p>&nbsp;</p>'
            '<p><a href="%s">%s</a></p><p>&nbsp;</p><p>%s</p>' % (
                CSS, e(tr("cr.tagline")), e(tr("cr.by")), people,
                e(tr("cr.data")), data, PLUGINS_PAGE, e(tr("cr.all")),
                e(tr("cr.hint"))))
