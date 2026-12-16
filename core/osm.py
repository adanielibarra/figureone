"""Detailed coast from OpenStreetMap.

OpenStreetMap has no land polygons, only coast lines with the land always
on their left. They are downloaded for the box of the map (Overpass API),
joined with the border of the box and turned into polygons; then the side
of the lines tells which polygons are land.
"""

import json
import math
from urllib.parse import quote

from qgis.core import QgsFeature, QgsGeometry, QgsPointXY, QgsSpatialIndex

from . import net
from .geo import LINE, polygons, valid

# private.coffee and overpass-api.de allow this use; the next one is only
# tried if the previous one fails
SERVERS = ("https://overpass-api.de/api/interpreter",
           "https://overpass.private.coffee/api/interpreter")
MAX_SIDE = 4.0  # degrees; with larger maps Natural Earth has enough detail

QUERY = """[out:json][timeout:120];
(way["natural"="coastline"](%(b)s);
wr["natural"="water"]["water"!~"river|pond|pool|wastewater|basin|stream|canal|ditch|moat"](%(b)s););
out geom;"""


def too_big(boxes):
    return (len(boxes) != 1 or boxes[0].width() > MAX_SIDE
            or boxes[0].height() > MAX_SIDE)


def download(box, feedback=None):
    b = "%.4f,%.4f,%.4f,%.4f" % (box.yMinimum(), box.xMinimum(),
                                 box.yMaximum(), box.xMaximum())

    def produce():
        error = None
        for url in SERVERS:
            try:
                body = ("data=" + quote(QUERY % {"b": b})).encode("ascii")
                data = json.loads(net.fetch(url, body, feedback))
                if data.get("remark"):  # timed out: the answer is partial
                    raise net.NetError(data["remark"])
                return data
            except (net.NetError, ValueError) as e:
                error = e
        raise net.NetError(str(error))
    return net.cached("osm1 " + b, 30, produce)


def _points(geometry):
    return [QgsPointXY(p["lon"], p["lat"]) for p in geometry or [] if p]


def land(data, box, inside=None):
    """Land polygons of the box. inside(point) says if a point is land
    when there is no coast near to decide it."""
    lines = [_points(e.get("geometry")) for e in data.get("elements", [])
             if e.get("type") == "way"
             and e.get("tags", {}).get("natural") == "coastline"]
    lines = [p for p in lines if len(p) > 1]
    frame = QgsGeometry.fromRect(box)
    if not lines:
        here = inside is None or inside(box.center())
        return polygons(frame) if here else []
    work = [QgsGeometry.fromPolylineXY(polygons(frame)[0][0])]
    for pts in lines:
        cut = QgsGeometry.fromPolylineXY(pts).intersection(frame)
        work.extend(g for g in cut.asGeometryCollection()
                    if g.type() == LINE and not g.isEmpty())
    noded = QgsGeometry.unaryUnion(work)
    faces = [f for f in QgsGeometry.polygonize([noded]).asGeometryCollection()
             if not f.isEmpty()]
    index, engines = QgsSpatialIndex(), []
    for i, f in enumerate(faces):
        engine = QgsGeometry.createGeometryEngine(f.constGet())
        engine.prepareGeometry()
        engines.append(engine)
        ft = QgsFeature(i)
        ft.setGeometry(f)
        index.addFeature(ft)
    votes = [0.0] * len(faces)
    for pts in lines:
        stride = max(1, len(pts) // 12)
        for i in range(0, len(pts) - 1, stride):
            a, b = pts[i], pts[i + 1]
            dx, dy = b.x() - a.x(), b.y() - a.y()
            size = math.hypot(dx, dy)
            if not size:
                continue
            mx, my = (a.x() + b.x()) / 2, (a.y() + b.y()) / 2
            off = min(1e-6, size / 10)
            for side in (1, -1):  # left is land, right is sea
                p = QgsPointXY(mx - side * dy / size * off,
                               my + side * dx / size * off)
                if not box.contains(p):
                    continue
                g = QgsGeometry.fromPointXY(p)
                for k in index.intersects(g.boundingBox()):
                    if engines[k].contains(g.constGet()):
                        votes[k] += side * size
                        break
    out = []
    for f, v in zip(faces, votes):
        is_land = v > 0
        if v == 0:
            is_land = inside is not None and inside(
                f.pointOnSurface().asPoint())
        if is_land:
            out.extend(polygons(f))
    return out


def water(data, smallest):
    """Lagoons, lakes and reservoirs, without those under 'smallest'
    square degrees (they would be specks on the printed map)."""
    out = []
    for e in data.get("elements", []):
        if e.get("tags", {}).get("natural") != "water":
            continue
        if e["type"] == "way":
            pts = _points(e.get("geometry"))
            if len(pts) < 4 or pts[0] != pts[-1]:
                continue
            g = QgsGeometry.fromPolygonXY([pts])
        else:
            shell, holes = (QgsGeometry.polygonize([QgsGeometry.unaryUnion(
                [QgsGeometry.fromPolylineXY(p) for p in
                 (_points(m.get("geometry")) for m in e.get("members", [])
                  if m.get("type") == "way"
                  and (m.get("role") == "inner") == inner)
                 if len(p) > 1])]) for inner in (False, True))
            if shell.isEmpty():
                continue
            g = QgsGeometry.unaryUnion(shell.asGeometryCollection())
            if not holes.isEmpty():
                g = g.difference(QgsGeometry.unaryUnion(
                    holes.asGeometryCollection()))
        if g.area() >= smallest:
            out.extend(polygons(valid(g)))
    return out
