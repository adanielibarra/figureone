"""Administrative limits from geoBoundaries (gbOpen release).

Each country has its own licence: it is read from the metadata and goes
into the text of sources.
"""

import json
from collections import Counter

from qgis.core import QgsGeometry, QgsPointXY

from . import net

API = "https://www.geoboundaries.org/api/current/gbOpen/%s/%s/"


def download(iso, level, feedback=None):
    """(geojson, metadata) of a country."""
    def meta():
        d = json.loads(net.fetch(API % (iso, level), None, feedback))
        return d[0] if isinstance(d, list) else d
    m = net.cached("gbm1 %s %s" % (iso, level), 30, meta)
    url = m.get("simplifiedGeometryGeoJSON") or m.get("gjDownloadURL")
    if not url:
        raise net.NetError("geoBoundaries: %s %s" % (iso, level))
    data = net.cached("gbd1 " + url, 365, lambda: json.loads(
        net.fetch(url, None, feedback)))
    return data, m


def rings(data):
    for f in data.get("features", []):
        g = f.get("geometry") or {}
        polys = g.get("coordinates") or []
        if g.get("type") == "Polygon":
            polys = [polys]
        elif g.get("type") != "MultiPolygon":
            continue
        for poly in polys:
            for ring in poly:
                yield ring


def inner_lines(data, boxes):
    """Limits between units, without the coast: the coast of these files is
    coarser and would be drawn twice."""
    segs = []
    for ring in rings(data):
        pts = [(round(p[0], 7), round(p[1], 7)) for p in ring]
        for a, b in zip(pts, pts[1:]):
            if a == b:
                continue
            x0, x1 = min(a[0], b[0]), max(a[0], b[0])
            y0, y1 = min(a[1], b[1]), max(a[1], b[1])
            if any(x1 >= r.xMinimum() and x0 <= r.xMaximum()
                   and y1 >= r.yMinimum() and y0 <= r.yMaximum()
                   for r in boxes):
                segs.append((a, b) if a < b else (b, a))
    count = Counter(segs)
    shared = [s for s, n in count.items() if n > 1]
    if len(shared) < 0.05 * len(count):  # units do not share vertices
        shared = list(count)
    if not shared:
        return QgsGeometry()
    return QgsGeometry.fromMultiPolylineXY(
        [[QgsPointXY(*a), QgsPointXY(*b)] for a, b in shared]).mergeLines()


def credit(meta):
    src = (meta.get("boundarySource") or "").strip()
    lic = (meta.get("boundaryLicense") or "").strip()
    return ", ".join(t for t in (src, lic) if t)
