"""Geometry helpers: the globe, map extents and panel projections.

Everything here works with QgsGeometry and plain Python, without extra
dependencies and without touching the project.
"""

import math

from qgis.core import (QgsCoordinateReferenceSystem, QgsCoordinateTransform,
                       QgsGeometry, QgsPointXY, QgsProject, QgsRectangle,
                       QgsWkbTypes)

from .compat import qenum

R = 6371000.0
WGS84 = QgsCoordinateReferenceSystem("EPSG:4326")
POLYGON = qenum(QgsWkbTypes, "GeometryType", "PolygonGeometry")
LINE = qenum(QgsWkbTypes, "GeometryType", "LineGeometry")
POINT = qenum(QgsWkbTypes, "GeometryType", "PointGeometry")


def transform(src, dst):
    return QgsCoordinateTransform(src, dst,
                                  QgsProject.instance().transformContext())


def proj_crs(text):
    crs = QgsCoordinateReferenceSystem()
    crs.createFromProj(text)
    return crs


def ortho_crs(lon, lat):
    return proj_crs("+proj=ortho +lat_0=%.5f +lon_0=%.5f +x_0=0 +y_0=0 "
                    "+R=6371000 +units=m +no_defs +type=crs" % (lat, lon))


def laea_crs(lon, lat):
    """Equal-area projection centred on the panel: no stretched countries."""
    return proj_crs("+proj=laea +lat_0=%.4f +lon_0=%.4f +x_0=0 +y_0=0 "
                    "+datum=WGS84 +units=m +no_defs +type=crs" % (lat, lon))


def utm_crs(lon, lat):
    if lat > 84 or lat < -80:
        return QgsCoordinateReferenceSystem("EPSG:%d"
                                            % (3413 if lat > 0 else 3031))
    zone = int((lon + 180) // 6) % 60 + 1
    return QgsCoordinateReferenceSystem(
        "EPSG:%d" % ((32600 if lat >= 0 else 32700) + zone))


def polygons(geom):
    """The polygon parts of any geometry, as lists of rings of points."""
    out = []
    for part in geom.asGeometryCollection() or [geom]:
        if part.isEmpty() or part.type() != POLYGON:
            continue
        out.extend(part.asMultiPolygon() if part.isMultipart()
                   else [part.asPolygon()])
    return [p for p in out if p]


def only_polygons(geom):
    polys = polygons(geom)
    return QgsGeometry.fromMultiPolygonXY(polys) if polys else QgsGeometry()


def valid(geom):
    return geom if geom.isGeosValid() else geom.makeValid()


# ------------------------------------------------------------------ globe

class Globe:
    """Orthographic view of the Earth. Rings are cut on the sphere, along
    the horizon, before projecting: cutting them later gives broken
    countries at the edge."""

    def __init__(self, lon, lat):
        self.lon, self.lat = lon, lat
        a, b = math.radians(lon), math.radians(lat)
        ca, sa, cb, sb = math.cos(a), math.sin(a), math.cos(b), math.sin(b)
        self.east = (-sa, ca, 0.0)
        self.north = (-sb * ca, -sb * sa, cb)
        self.up = (cb * ca, cb * sa, sb)

    def _view(self, p):
        """(x, y, depth) of a lon/lat point on the unit sphere."""
        a, b = math.radians(p.x()), math.radians(p.y())
        v = (math.cos(b) * math.cos(a), math.cos(b) * math.sin(a),
             math.sin(b))
        return tuple(sum(i * j for i, j in zip(v, w))
                     for w in (self.east, self.north, self.up))

    def visible(self, p):
        return self._view(p)[2] > 0

    def point(self, p):
        x, y, _ = self._view(p)
        return QgsPointXY(x * R, y * R)

    @staticmethod
    def _cross(a, b):
        t = a[2] / (a[2] - b[2])
        x, y = a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])
        n = math.hypot(x, y) or 1.0
        return (x / n, y / n, 0.0)

    def ring(self, points):
        pts = [self._view(p) for p in points]
        if len(pts) > 1 and pts[0] != pts[-1]:
            pts.append(pts[0])
        if all(p[2] <= 0 for p in pts):
            return []
        out, left = [], None
        first_in = None
        for a, b in zip(pts, pts[1:]):
            if a[2] > 0:
                out.append(a)
            if (a[2] > 0) != (b[2] > 0):
                c = self._cross(a, b)
                if a[2] > 0:       # goes behind the horizon
                    left = c
                    out.append(c)
                else:              # comes back: follow the horizon
                    if left is None:
                        first_in = c
                    else:
                        out.extend(self._arc(left, c))
                        left = None
                    out.append(c)
        if first_in is not None and left is not None:
            out.extend(self._arc(left, first_in))
        if len(out) < 3:
            return []
        out.append(out[0])
        return [QgsPointXY(x * R, y * R) for x, y, _ in out]

    @staticmethod
    def _arc(a, b):
        t0, t1 = math.atan2(a[1], a[0]), math.atan2(b[1], b[0])
        d = (t1 - t0 + math.pi) % (2 * math.pi) - math.pi
        n = int(abs(d) / 0.02)
        return [(math.cos(t0 + d * i / (n + 1)),
                 math.sin(t0 + d * i / (n + 1)), 0.0)
                for i in range(1, n + 1)]

    def geometry(self, geom):
        polys = []
        for poly in polygons(geom):
            rings = [r for r in (self.ring(q) for q in poly) if r]
            if rings:
                polys.append(rings)
        if not polys:
            return QgsGeometry()
        return only_polygons(valid(QgsGeometry.fromMultiPolygonXY(polys)))

    def disc(self):
        pts = [QgsPointXY(R * math.cos(math.radians(i)),
                          R * math.sin(math.radians(i)))
               for i in range(0, 361)]
        return QgsGeometry.fromPolygonXY([pts])

    def graticule(self, step=30):
        lines = []

        def add(points):
            run = []
            for p in points + [None]:
                if p is not None and self.visible(p):
                    run.append(self.point(p))
                else:
                    if len(run) > 1:
                        lines.append(run)
                    run = []
        for lon in range(-180, 180, step):
            add([QgsPointXY(lon, lat) for lat in range(-90, 91, 2)])
        for lat in range(-90 + step, 90, step):
            add([QgsPointXY(lon, lat) for lon in range(-180, 181, 2)])
        return QgsGeometry.fromMultiPolylineXY(lines)


# ---------------------------------------------------------------- extents

def unit(p):
    a, b = math.radians(p.x()), math.radians(p.y())
    return (math.cos(b) * math.cos(a), math.cos(b) * math.sin(a), math.sin(b))


def turn_point(p, centre, angle):
    """p turned counterclockwise around centre (degrees). It takes a point
    of the frame to the map when the map is turned clockwise."""
    if not angle:
        return QgsPointXY(p)
    a = math.radians(angle)
    x, y = p.x() - centre.x(), p.y() - centre.y()
    return QgsPointXY(centre.x() + x * math.cos(a) - y * math.sin(a),
                      centre.y() + x * math.sin(a) + y * math.cos(a))


def long_side(geom):
    """Bearing (-90 to 90 degrees, clockwise from north) of the long side
    of the narrowest rectangle that holds a geometry. None if square."""
    hull = geom.convexHull()
    if hull.type() == POINT or hull.isEmpty():
        return None
    if hull.type() == LINE:
        v = hull.asPolyline()
        sides = [(v[0], v[-1])]
    else:
        box = hull.orientedMinimumBoundingBox()[0]
        if box.isEmpty():
            return None
        v = box.asPolygon()[0]
        sides = sorted(((v[0], v[1]), (v[1], v[2])),
                       key=lambda t: t[0].distance(t[1]))
        if sides[1][0].distance(sides[1][1]) < 1.05 * sides[0][0].distance(
                sides[0][1]):
            return None
    a, b = sides[-1]
    out = math.degrees(math.atan2(b.x() - a.x(), b.y() - a.y())) % 180
    return out - 180 if out > 90 else out


def rect_points(rect, n=24):
    """Points on the border and inside of a rectangle."""
    out = []
    for i in range(n + 1):
        for j in range(n + 1):
            out.append(QgsPointXY(
                rect.xMinimum() + rect.width() * i / n,
                rect.yMinimum() + rect.height() * j / n))
    return out


def lonlat_boxes(rect, crs, lon0, angle=0.0):
    """Longitude/latitude boxes that cover a map extent. Two boxes when it
    crosses the 180 degree meridian."""
    back = transform(crs, WGS84)
    xs, ys = [], []
    for p in rect_points(rect):
        p = turn_point(p, rect.center(), angle)
        try:
            q = back.transform(p)
        except Exception:  # outside the projection
            continue
        if not (math.isfinite(q.x()) and math.isfinite(q.y())):
            continue
        xs.append((q.x() - lon0 + 180) % 360 - 180)
        ys.append(q.y())
    if not xs:
        return [QgsRectangle(-180, -90, 180, 90)]
    mx = max(0.02 * (max(xs) - min(xs)), 1e-4)
    my = max(0.02 * (max(ys) - min(ys)), 1e-4)
    a, b = lon0 + min(xs) - mx, lon0 + max(xs) + mx
    y0, y1 = max(-90, min(ys) - my), min(90, max(ys) + my)
    if b - a >= 350:
        return [QgsRectangle(-180, y0, 180, y1)]
    if a < -180:
        return [QgsRectangle(a + 360, y0, 180, y1),
                QgsRectangle(-180, y0, b, y1)]
    if b > 180:
        return [QgsRectangle(a, y0, 180, y1),
                QgsRectangle(-180, y0, b - 360, y1)]
    return [QgsRectangle(a, y0, b, y1)]


def project_polygons(geom, crs, lon0, lat0, step=0.5):
    """Polygons to a panel projection, without the parts of the far side
    of the Earth, which an azimuthal projection tears apart."""
    c = unit(QgsPointXY(lon0, lat0))
    limit = math.cos(math.radians(140))
    tr = transform(WGS84, crs)
    out = []
    for poly in polygons(geom):
        if any(sum(i * j for i, j in zip(unit(p), c)) < limit
               for p in poly[0][::5]):
            continue
        g = QgsGeometry.fromPolygonXY(poly).densifyByDistance(step)
        try:
            g.transform(tr)
        except Exception:
            continue
        out.extend(polygons(valid(g)))
    return QgsGeometry.fromMultiPolygonXY(out) if out else QgsGeometry()


def main_body(geom, anchor=None):
    """Extent of a country without its far-away territories (Spain without
    the Canary Islands, unless the study area is there).

    Starts with the largest part and adds the parts that are near. anchor
    is the extent of the study area, in the same projection."""
    parts = [QgsGeometry.fromPolygonXY(p) for p in polygons(geom)]
    if not parts:
        return QgsRectangle()
    parts.sort(key=lambda g: -g.area())
    boxes = [p.boundingBox() for p in parts]

    def grow(box, rest, least=0.0):
        box = QgsRectangle(box)
        rest = list(rest)
        while True:
            gap = max(least, 0.15 * max(box.width(), box.height()))
            near = box.buffered(gap)
            hit = [b for b in rest if near.intersects(b)]
            if not hit:
                return box
            for b in hit:
                box.combineExtentWith(b)
                rest.remove(b)

    body = grow(boxes[0], boxes[1:])
    if anchor is None or body.buffered(
            0.1 * max(body.width(), body.height())).contains(anchor):
        return body
    both = QgsRectangle(body)
    both.combineExtentWith(anchor)
    size = max(body.width(), body.height())
    near = min(boxes, key=lambda b: b.center().sqrDist(anchor.center()))
    others = [b for b in boxes if b is not near]
    if max(both.width(), both.height()) <= 3 * size:
        both.combineExtentWith(grow(near, others, 0.08 * size))
        return both
    # Too far (French Guiana from France): the map shows that part only
    far = grow(near, others)
    far.combineExtentWith(anchor)
    return far


def fit(rect, width, height, margin=0.0):
    """The smallest extent with the shape of the frame that holds rect,
    with a margin (fraction) on every side."""
    w = max(rect.width(), 1e-9) * (1 + 2 * margin)
    h = max(rect.height(), 1e-9) * (1 + 2 * margin)
    k = max(w / width, h / height)
    w, h = width * k, height * k
    c = rect.center()
    return QgsRectangle(c.x() - w / 2, c.y() - h / 2,
                        c.x() + w / 2, c.y() + h / 2)


def rect_to(rect, src, dst):
    """Extent of a rectangle in another projection."""
    tr = transform(src, dst)
    out = QgsRectangle()
    out.setNull()
    for p in rect_points(rect, 8):
        try:
            q = tr.transform(p)
        except Exception:
            continue
        if math.isfinite(q.x()) and math.isfinite(q.y()):
            if out.isNull():
                out = QgsRectangle(q.x(), q.y(), q.x(), q.y())
            else:
                out.combineExtentWith(q.x(), q.y())
    return out


def rect_polygon(rect, src, dst, n=20, angle=0.0):
    """Outline of an extent drawn in another projection (curved sides)."""
    x0, x1 = rect.xMinimum(), rect.xMaximum()
    y0, y1 = rect.yMinimum(), rect.yMaximum()
    pts = ([(x0 + (x1 - x0) * i / n, y0) for i in range(n)]
           + [(x1, y0 + (y1 - y0) * i / n) for i in range(n)]
           + [(x1 - (x1 - x0) * i / n, y1) for i in range(n)]
           + [(x0, y1 - (y1 - y0) * i / n) for i in range(n + 1)])
    tr = transform(src, dst)
    return QgsGeometry.fromPolygonXY(
        [[tr.transform(turn_point(QgsPointXY(x, y), rect.center(), angle))
          for x, y in pts]])
