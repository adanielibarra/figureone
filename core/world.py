"""The bundled world layers (Natural Earth 5.2, public domain)."""

import os

from qgis.core import (QgsFeatureRequest, QgsGeometry, QgsRectangle,
                       QgsVectorLayer)

DATA = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data")
# the regions go in their own file: GitHub takes up to 25 MB per file
FILES = {"regions": "regions.gpkg"}


def quoted(text):
    return "'" + str(text).replace("'", "''") + "'"


def features(name, boxes=None, expression=None):
    path = os.path.join(DATA, FILES.get(name, "world.gpkg"))
    layer = QgsVectorLayer("%s|layername=%s" % (path, name), name, "ogr")
    if not layer.isValid():
        raise RuntimeError("%s: %s" % (path, name))
    seen = set()
    for box in boxes or [None]:
        req = QgsFeatureRequest()
        if expression:
            req.setFilterExpression(expression)
        if box is not None:
            req.setFilterRect(box)
        for f in layer.getFeatures(req):
            if f.id() not in seen:
                seen.add(f.id())
                yield f


def countries(lang):
    """[(name, code)] sorted by name."""
    return sorted(((f[lang], f["code"]) for f in features("countries")),
                  key=lambda t: t[0].lower())


def country(code):
    return next(features("countries",
                         expression='"code" = ' + quoted(code)), None)


def locate(geom):
    """(country code, {region ids}) of a study area in lon/lat.

    Areas at sea get the nearest country. Regions that are only touched by
    the edge (under 5 % of the land of the study area) do not count."""
    box = geom.boundingBox()
    hits = []
    for f in features("regions", [box]):
        g = f.geometry()
        if not g.intersects(geom):
            continue
        part = g.intersection(geom)
        size = part.area() or part.length() or 1.0
        if part.isEmpty():
            size = 1e-12
        hits.append((size, f["code"], f.id()))
    if hits:
        total = sum(h[0] for h in hits)
        by_code = {}
        for size, code, _ in hits:
            by_code[code] = by_code.get(code, 0) + size
        code = max(by_code, key=by_code.get)
        ids = {i for s, c, i in hits if c == code and s >= 0.05 * total}
        if not ids:
            ids = {max(h for h in hits if h[1] == code)[2]}
        return code, ids
    for reach in (0.5, 2, 8, 30):
        near = [(f.geometry().distance(geom), f["code"], f.id())
                for f in features("regions", [box.buffered(reach)])]
        near = [n for n in near if n[0] <= reach]
        if near:
            _, code, fid = min(near)
            return code, {fid}
    return None, set()


def is_land(point):
    g = QgsGeometry.fromPointXY(point)
    box = QgsRectangle(point.x() - 1e-6, point.y() - 1e-6,
                       point.x() + 1e-6, point.y() + 1e-6)
    return any(f.geometry().contains(g) for f in features("countries", [box]))


def disputed(boxes, lang):
    out = []
    for f in features("disputed", boxes):
        g = f.geometry()
        if any(g.intersects(QgsGeometry.fromRect(b)) for b in boxes):
            out.append(f[lang])
    return sorted(set(n for n in out if n))
