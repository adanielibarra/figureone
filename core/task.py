"""Download of the detailed layers in the background."""

import math

from qgis.core import (Qgis, QgsFeedback, QgsMessageLog, QgsRectangle,
                       QgsTask)

from . import gb, osm, world
from .compat import qenum


def needs(p):
    """What has to be downloaded, as a key; None if nothing."""
    o = p["o"]
    key = (p["osm"], (p["code"], o["admin"]) if o["admin"] else "")
    return key if any(key) else None


def wide_box(box):
    """A larger box, square on the ground: it also holds the map of the
    other formats and turns, so trying them needs no new download."""
    c = box.center()
    k = max(0.1, math.cos(math.radians(c.y())))
    side = max(box.width() * k, box.height()) * 1.5
    top = osm.MAX_SIDE
    w = max(box.width(), min(top, side / k))
    h = max(box.height(), min(top, side))
    return QgsRectangle(c.x() - w / 2, c.y() - h / 2,
                        c.x() + w / 2, c.y() + h / 2)


def covers(got, p):
    """True if what was downloaded is enough for this figure."""
    box = got.get("box")
    return box is not None and all(box.contains(b) for b in p["boxes"])


class DownloadTask(QgsTask):
    def __init__(self, p):
        super().__init__("FigureOne", qenum(QgsTask, "Flag", "CanCancel"))
        self.p, self.got, self.warnings = p, {}, []
        self.net = QgsFeedback()

    def cancel(self):
        self.net.cancel()
        super().cancel()

    def _fail(self, key, error):
        QgsMessageLog.logMessage("%s: %s" % (key, error), "FigureOne",
                                 qenum(Qgis, "MessageLevel", "Warning"))
        self.warnings.append((key, str(error)[:160]))

    def run(self):
        p, o, boxes = self.p, self.p["o"], self.p["boxes"]
        if len(boxes) == 1:
            boxes = [wide_box(boxes[0])]
            self.got["box"] = boxes[0]
        if p["osm"]:
            try:
                box = boxes[0]
                data = osm.download(box, self.net)
                if not self.isCanceled():
                    mm = p["boxes"][0].width() / p["w"]  # degrees per mm, roughly
                    self.got["water"] = osm.water(data, 0.6 * mm * mm)
                    self.got["land"] = osm.land(data, box, world.is_land)
            except Exception as e:
                self.got.pop("land", None)
                self._fail("warn.osm_fail", e)
        if o["admin"] and not self.isCanceled():
            try:
                data, meta = gb.download(p["country"]["iso"], o["admin"],
                                         self.net)
                lines = gb.inner_lines(data, boxes)
                if not lines.isEmpty():
                    self.got["admin"] = lines
                    self.got["admin_meta"] = meta
            except Exception as e:
                self._fail("warn.gb_fail", e)
        return not self.isCanceled()
