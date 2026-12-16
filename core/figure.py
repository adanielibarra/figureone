"""The figure: plan() works out panels, projections and extents; compose()
draws them in a QGIS print layout. Downloads go between the two."""

import math
import os
import re

from qgis.core import (Qgis, QgsDistanceArea, QgsFeature,
                       QgsField, QgsGeometry, QgsLayoutItemLabel, QgsLayoutItemLegend,
                       QgsLayoutItemMap, QgsLayoutItemMapGrid,
                       QgsLayoutItemPicture, QgsLayoutItemScaleBar,
                       QgsLayoutMeasurement, QgsLayoutPoint,
                       QgsLayoutSize, QgsLegendRenderer,
                       QgsLegendStyle,
                       QgsFillSymbol, QgsLineSymbol,
                       QgsMarkerSymbol, QgsPalLayerSettings, QgsPointXY,
                       QgsPrintLayout, QgsProject, QgsRasterLayer,
                       QgsRectangle, QgsSingleSymbolRenderer,
                       QgsTextBufferSettings, QgsTextFormat, QgsUnitTypes,
                       QgsVectorFileWriter, QgsVectorLayer,
                       QgsVectorLayerSimpleLabeling)
from qgis.PyQt.QtCore import Qt, QVariant
from qgis.PyQt.QtGui import QColor, QFont
from qgis.PyQt.QtSvg import QSvgRenderer

from . import gb, geo, osm, world
from .compat import qenum
from .i18n import tr_in

HERE = os.path.dirname(os.path.dirname(__file__))
MM = qenum(QgsUnitTypes, "LayoutUnit", "LayoutMillimeters")
EOX = ("type=xyz&url=https://tiles.maps.eox.at/wmts/1.0.0/s2cloudless_3857/"
       "default/g/%7Bz%7D/%7By%7D/%7Bx%7D.jpg&zmin=0&zmax=14")

# name: locator panels, from the widest to the closest. The panels of
# countries and regions are always square
TEMPLATES = {"classic": ("globe", "country"),
             "scales": ("country", "region"),
             "long": ("globe", "country", "region"),
             "wide": ("globe", "country", "region"),
             "vertical": ("globe", "country"),
             "strip": ("globe", "country"),
             "grid": ("globe", "country", "region"),
             "inset": ()}
SQUARES = ("strip", "grid")  # all the panels are square: no free height
SPOTS = ("tl", "tc", "tr", "bl", "bc", "br")
WIDTHS = (("elsevier1", 90), ("elsevier15", 140), ("elsevier2", 190),
          ("nature1", 89), ("nature2", 183), ("custom", 0))
MAX_HEIGHT = 230.0

# The differences in lightness are kept in grey: they survive a printer
PALETTES = {
    "classic": dict(sea="#e3eef5", land="#f1f0eb", country="#d5cfbf",
                    region="#8da5bf", line="#8c8c8c", edge="#4d4d4d",
                    mark="#c8102e"),
    "grey": dict(sea="#ffffff", land="#ececec", country="#cfcfcf",
                 region="#8f8f8f", line="#8c8c8c", edge="#404040",
                 mark="#000000"),
    "white": dict(sea="#ffffff", land="#ffffff", country="#e6e6e6",
                  region="#b3b3b3", line="#707070", edge="#202020",
                  mark="#c8102e")}

DEFAULTS = dict(
    layer=None, only_selected=False, canvas=None, country="",
    template="classic", width=190.0, height=0.0, margin=0.15, rotation=0.0,
    country_margin=0.15, inset_corner="tr", font="Arial", size=7.0,
    letters="(a)", letter_order="wide", own_letters=None,
    letter_spot="tl", backing="soft",
    coords="all", scalebars=True, locator_scales=False,
    scale_spot="auto", north=True, north_file="", north_size=9.0,
    north_spot="auto", legend=False, legend_spot="auto", names=True,
    study_name="", lang="en", palette="classic", base="vector",
    coast="osm", lakes=True, admin="", study_style="figure",
    extra_layers=(), crs=None)


class FigureError(Exception):
    pass


class Panel:
    def __init__(self, kind, x, y, w, h):
        self.kind, self.x, self.y, self.w, self.h = kind, x, y, w, h
        self.crs = self.extent = None
        self.lon = self.lat = 0.0
        self.left = self.bottom = True  # side of the coordinates
        self.turn = 0.0  # degrees, clockwise as in QGIS

    def at(self, x, y):
        """Map point at x, y mm from the bottom left of the frame."""
        e, k = self.extent, self.extent.width() / self.w
        return geo.turn_point(
            QgsPointXY(e.xMinimum() + x * k, e.yMinimum() + y * k),
            e.center(), self.turn)

    def view(self):
        """North-up extent that holds all that is seen."""
        return QgsGeometry.fromPolygonXY([[
            self.at(x, y) for x, y in ((0, 0), (self.w, 0), (self.w, self.h),
                                       (0, self.h), (0, 0))]]).boundingBox()


# ------------------------------------------------------------------ plan

def study_geometry(o):
    """(outline in lon/lat, extent, its projection) of the study area."""
    layer = o["layer"]
    if layer is None:
        if not o["canvas"]:
            raise FigureError("err.no_study")
        rect, crs = o["canvas"]
        g = geo.rect_polygon(rect, crs, geo.WGS84)
        return g, QgsRectangle(rect), crs
    crs = layer.crs()
    if not crs.isValid():
        raise FigureError("err.no_crs")
    if isinstance(layer, QgsVectorLayer):
        feats = (layer.getSelectedFeatures() if o["only_selected"]
                 else layer.getFeatures())
        rect = QgsRectangle()
        rect.setNull()
        geoms = []
        for f in feats:
            if not f.hasGeometry() or f.geometry().isEmpty():
                continue
            g = QgsGeometry(f.geometry())
            b = g.boundingBox()
            if rect.isNull():
                rect = QgsRectangle(b)
            else:
                rect.combineExtentWith(b)
            if len(geoms) < 3000:
                geoms.append(g)
        if not geoms:
            raise FigureError("err.empty")
        tol = max(rect.width(), rect.height()) / 1500
        thin = []
        for g in geoms:
            s = g.simplify(tol) if tol else g
            thin.append(geo.valid(g if s.isEmpty() else s))
        whole = QgsGeometry.unaryUnion(thin)
        if whole.isEmpty():
            whole = QgsGeometry.fromRect(rect)
    else:
        rect = layer.extent()
        if rect.isEmpty():
            raise FigureError("err.empty")
        whole = QgsGeometry.fromRect(rect).densifyByCount(10)
    try:
        whole.transform(geo.transform(crs, geo.WGS84))
    except Exception:
        raise FigureError("err.no_crs")
    b = whole.boundingBox()
    if b.isNull() or abs(b.yMaximum()) > 90.01 or abs(b.yMinimum()) > 90.01:
        raise FigureError("err.no_crs")
    return whole, rect, crs


def study_crs(o, crs, lon, lat, span):
    """Projection of the main map: the chosen one, that of the layer if it
    is fit for measuring, else UTM (or equal-area if it is very wide)."""
    if o["crs"] is not None and o["crs"].isValid():
        return o["crs"]
    if not crs.isGeographic() and crs.authid() not in (
            "EPSG:3857", "EPSG:900913", "EPSG:3395", "EPSG:54004"):
        return crs
    return geo.utm_crs(lon, lat) if span <= 8 else geo.laea_crs(lon, lat)


def pad_mm(o):
    """Room for the coordinates outside a frame."""
    return (o["size"] - 1) * 0.3528 * 1.15 + 1.4


def suggest(aspect):
    """Template that suits the shape (height / width) of the study area."""
    return "long" if aspect > 1.8 else "wide" if aspect < 0.55 else "classic"


def arrange(o, aspect):
    """Page size and frames (mm). aspect is height/width of the study."""
    name, w, tall = o["template"], float(o["width"]), float(o["height"])
    if name in SQUARES:
        tall = 0.0
    kinds = TEMPLATES[name]
    pa = pad_mm(o) if o["coords"] == "all" else 0.0
    pm = pad_mm(o) if o["coords"] != "none" else 0.0
    build = {"inset": _inset, "strip": _strip, "grid": _grid,
             "vertical": _rows, "wide": _rows}.get(name, _column)
    h, panels = build(o, kinds, w, tall, aspect, pa, pm)
    if min(min(q.w, q.h) for q in panels) < 10:
        raise FigureError("err.low")
    return w, h, panels


EDGE, GAP = 0.4, 2.2


def _limits(x, low, high):
    return min(high, max(low, x))


def _inset(o, kinds, w, tall, aspect, pa, pm):
    mw = w - 2 * EDGE - pm
    h = tall or min(MAX_HEIGHT, mw * _limits(aspect, 0.5, 1.35) + pm
                    + 2 * EDGE)
    main = Panel("study", EDGE + pm, EDGE, mw, h - 2 * EDGE - pm)
    side = min(_limits(0.28 * min(mw, main.h * 1.2), 18.0, 45.0),
               0.5 * min(mw, main.h))
    c, gap = o["inset_corner"], 1.2
    return h, [main, Panel(
        "inset",
        main.x + gap if "l" in c else main.x + main.w - side - gap,
        main.y + gap if "t" in c else main.y + main.h - side - gap,
        side, side)]


def _column(o, kinds, w, tall, aspect, pa, pm):
    """Square locators in a column on the left, study area on the right."""
    n, bottom = len(kinds), max(pa, pm)
    # nothing is written under the globe
    inner = sum((0 if k == "globe" else pa) + GAP for k in kinds[:-1])
    if o["template"] == "long":
        a, free = _limits(aspect, 1.0, 2.6), w - 2 * EDGE - pa - GAP - pm
        s = min((a * free - inner) / (n + a), 0.5 * free)
    else:
        s = 0.31 * w - EDGE - pa
    room = (tall or MAX_HEIGHT) - 2 * EDGE - bottom
    s = min(s, (room - inner) / n)
    mh = room if tall else n * s + inner
    spread = (mh - n * s - inner) / (n - 1)
    panels, y = [], EDGE
    for k in kinds:
        panels.append(Panel(k, EDGE + pa, y, s, s))
        y += s + (0 if k == "globe" else pa) + GAP + spread
    x = EDGE + pa + s + GAP
    main = Panel("study", x, EDGE, w - x - EDGE - pm, mh)
    main.left = False
    return mh + 2 * EDGE + bottom, panels + [main]


def _rows(o, kinds, w, tall, aspect, pa, pm):
    """Square locators in a row on top, study area below."""
    n = len(kinds)
    left = [0 if k == "globe" else pa for k in kinds]
    s = (w - 2 * EDGE - (n - 1) * GAP - sum(left)) / n
    if tall:  # leave at least half of the figure for the study area
        s = min(s, 0.45 * tall)
    spread = (w - 2 * EDGE - n * s - (n - 1) * GAP - sum(left)) / (n - 1)
    panels, x = [], EDGE
    for k, p in zip(kinds, left):
        panels.append(Panel(k, x + p, EDGE, s, s))
        x += p + s + GAP + spread
    top = EDGE + s + pa + GAP
    mw = w - 2 * EDGE - pm
    ratio = (_limits(aspect, 0.3, 0.75) if o["template"] == "wide"
             else _limits(aspect, 0.6, 1.35))
    h = tall or min(MAX_HEIGHT, top + mw * ratio + pm + EDGE)
    return h, panels + [Panel("study", EDGE + pm, top, mw,
                              h - top - pm - EDGE)]


def _strip(o, kinds, w, tall, aspect, pa, pm):
    """Everything in one row of squares."""
    names = kinds + ("study",)
    left = [0 if k == "globe" else pm if k == "study" else pa
            for k in names]
    s = (w - 2 * EDGE - 2 * GAP - sum(left)) / 3
    bottom = max(pa, pm)
    panels, x = [], EDGE
    for k, p in zip(names, left):
        panels.append(Panel(k, x + p, EDGE, s, s))
        x += p + s + GAP
    return s + 2 * EDGE + bottom, panels


def _grid(o, kinds, w, tall, aspect, pa, pm):
    """Two by two: globe and country, region and study area."""
    right = max(pa, pm)
    s = (w - 2 * EDGE - GAP - pa - right) / 2
    panels = []
    for i, k in enumerate(kinds + ("study",)):
        q = Panel(k, EDGE + pa + (i % 2) * (s + GAP),
                  EDGE + (i // 2) * (s + pa + GAP), s, s)
        q.left = i % 2 == 0
        panels.append(q)
    return 2 * s + GAP + pa + right + 2 * EDGE, panels


def plan(options):
    o = dict(DEFAULTS)
    o.update(options)
    shape, rect, src = study_geometry(o)
    box = shape.boundingBox()
    c = box.center()
    lon, lat = c.x(), c.y()
    code, ids = world.locate(shape)
    if o["country"] and o["country"] != code:
        code, ids = o["country"], set()
    if code is None:
        raise FigureError("err.no_country")
    main_crs = study_crs(o, src, lon, lat, max(box.width(), box.height()))
    area = (QgsRectangle(rect) if main_crs == src
            else geo.rect_to(rect, src, main_crs))
    turn = float(o["rotation"])
    if turn and o["layer"] is not None and not area.isNull():
        area = _turned_area(shape, main_crs, area.center(), turn)
    if area.isNull():
        raise FigureError("err.no_crs")
    unit = 0.01 if main_crs.isGeographic() else 1000.0
    if max(area.width(), area.height()) < unit / 50:  # a single point
        area.grow(unit * 2.5)
    small = max(area.width(), area.height()) * 0.05
    if area.width() < small or area.height() < small:
        area.grow(small)
    w, h, panels = arrange(o, area.height() / area.width())
    p = dict(o=o, w=w, h=h, panels=panels, shape=shape, lon=lon, lat=lat,
             code=code, ids=ids, warnings=[])
    main = next(q for q in panels if q.kind == "study")
    main.crs, main.lon, main.lat, main.turn = main_crs, lon, lat, turn
    p["aspect"] = area.height() / area.width()
    if turn and not o["north"]:
        p["warnings"].append(("warn.turned",))
    main.extent = geo.fit(area, main.w, main.h,
                          o["margin"] if o["layer"] is not None else 0.0)
    country = world.country(code)
    p["country"] = country
    if country is None:
        raise FigureError("err.no_country")
    for q in panels:
        if q.kind in ("country", "inset"):
            _country_view(q, country, shape, o["country_margin"])
        elif q.kind == "region":
            _region_view(q, p)
        elif q.kind == "globe":
            q.lon, q.lat = lon, lat * 0.75
            q.crs = geo.ortho_crs(q.lon, q.lat)
            s = geo.R * 1.015
            q.extent = geo.fit(QgsRectangle(-s, -s, s, s), q.w, q.h)
    boxes = geo.lonlat_boxes(main.extent, main.crs, lon, turn)
    p["boxes"] = boxes
    p["osm"] = o["coast"] == "osm" and o["base"] == "vector"
    if p["osm"] and osm.too_big(boxes):
        p["osm"] = False
        p["warnings"].append(("warn.osm_big",))
    seen = list(boxes)
    for q in panels:
        if q.kind in ("country", "inset", "region"):
            seen += geo.lonlat_boxes(q.extent, q.crs, q.lon)
    names = world.disputed(seen, o["lang"])
    if names:
        p["warnings"].append(("warn.disputed", ", ".join(names[:5])
                              + (", etc" if len(names) > 5 else "")))
    for lay in o["extra_layers"]:
        if re.search(r"google|bing|virtualearth|here\.com|mapbox",
                     lay.source(), re.I):
            p["warnings"].append(("warn.licence", lay.name()))
    return p


def _turned_area(shape, crs, centre, turn):
    """Extent of the study area measured along the sides of a turned map:
    it fits closer than that of the north-up extent."""
    g = QgsGeometry(shape)
    g.transform(geo.transform(geo.WGS84, crs))
    box = QgsRectangle()
    box.setNull()
    for v in g.vertices():
        t = geo.turn_point(QgsPointXY(v.x(), v.y()), centre, -turn)
        if box.isNull():
            box = QgsRectangle(t.x(), t.y(), t.x(), t.y())
        else:
            box.combineExtentWith(t.x(), t.y())
    c = geo.turn_point(box.center(), centre, turn)
    w, h = box.width() / 2, box.height() / 2
    return QgsRectangle(c.x() - w, c.y() - h, c.x() + w, c.y() + h)


def align_angle(options):
    """Turn that leaves the long side of the study area upright or level,
    whichever is closer. 0 if it has no long side."""
    p = plan(dict(options, rotation=0.0))
    main = next(q for q in p["panels"] if q.kind == "study")
    g = QgsGeometry(p["shape"])
    g.transform(geo.transform(geo.WGS84, main.crs))
    a = geo.long_side(g)
    if a is None:
        return 0.0
    return round(-a if abs(a) <= 45 else math.copysign(90, a) - a, 1)


def _country_view(q, country, shape, margin):
    g = country.geometry()
    big = max((QgsGeometry.fromPolygonXY(x) for x in geo.polygons(g)),
              key=lambda t: t.area())
    c = big.centroid().asPoint()
    for _ in range(2):  # the second time, centred on what is shown
        crs = geo.laea_crs(c.x(), c.y())
        flat = geo.project_polygons(g, crs, c.x(), c.y(), 1.0)
        anchor = geo.rect_to(shape.boundingBox(), geo.WGS84, crs)
        body = geo.main_body(flat, None if anchor.isNull() else anchor)
        c = geo.transform(crs, geo.WGS84).transform(body.center())
    q.crs = geo.laea_crs(c.x(), c.y())
    q.lon, q.lat = c.x(), c.y()
    flat = geo.project_polygons(g, q.crs, q.lon, q.lat, 1.0)
    anchor = geo.rect_to(shape.boundingBox(), geo.WGS84, q.crs)
    q.extent = geo.fit(geo.main_body(
        flat, None if anchor.isNull() else anchor), q.w, q.h, margin)


def _region_view(q, p):
    geoms = [f.geometry() for f in world.features(
        "regions", expression='"code" = ' + world.quoted(p["code"]))
        if f.id() in p["ids"]]
    if not geoms:
        raise FigureError("err.no_region")
    c = (p["lon"], p["lat"])
    crs = geo.laea_crs(*c)
    flat = geo.project_polygons(
        QgsGeometry.unaryUnion(geoms), crs, c[0], c[1], 0.2)
    anchor = geo.rect_to(p["shape"].boundingBox(), geo.WGS84, crs)
    body = geo.main_body(flat, anchor)
    body.combineExtentWith(anchor)
    main = next(x for x in p["panels"] if x.kind == "study")
    view = geo.rect_to(main.view(), main.crs, crs)
    if max(view.width(), view.height()) < 3 * max(body.width(),
                                                  body.height()):
        body.combineExtentWith(view)  # the study box is seen whole
    q.crs, (q.lon, q.lat) = crs, c
    q.extent = geo.fit(body, q.w, q.h, p["o"]["country_margin"])


# ---------------------------------------------------------------- layers

class Store:
    """Creates the layers of the figure: in memory for the preview, in a
    GeoPackage when the layout is kept (memory layers are lost when the
    project is closed)."""

    def __init__(self, path=None):
        self.path, self.layers = path, []

    def add(self, name, kind, items, crs, symbol, label=None):
        """items: [(geometry, text)]. An empty layer is not created."""
        items = [(g, t) for g, t in items if g is not None
                 and not g.isEmpty()]
        if not items:
            return None
        lay = QgsVectorLayer(kind, name, "memory")
        lay.setCrs(crs)
        pr = lay.dataProvider()
        pr.addAttributes([QgsField("name", QVariant.String)])
        lay.updateFields()
        feats = []
        for g, text in items:
            f = QgsFeature(lay.fields())
            g = QgsGeometry(g)
            g.convertToMultiType()
            f.setGeometry(g)
            f.setAttributes([text])
            feats.append(f)
        pr.addFeatures(feats)
        lay.updateExtents()
        if self.path:
            lay = self._save(lay, name, crs)
        lay.setRenderer(QgsSingleSymbolRenderer(symbol))
        if label is not None:
            s = QgsPalLayerSettings()
            s.fieldName = "name"
            s.setFormat(label)
            if hasattr(Qgis, "LabelPlacement"):
                s.placement = Qgis.LabelPlacement.Horizontal
            else:
                s.placement = QgsPalLayerSettings.Horizontal
            lay.setLabeling(QgsVectorLayerSimpleLabeling(s))
            lay.setLabelsEnabled(True)
        self.layers.append(lay)
        return lay

    def _save(self, lay, name, crs):
        opt = QgsVectorFileWriter.SaveVectorOptions()
        opt.driverName = "GPKG"
        opt.layerName = re.sub(r"\W+", "_", name).strip("_").lower()
        action = getattr(QgsVectorFileWriter, "ActionOnExistingFile",
                         QgsVectorFileWriter)
        opt.actionOnExistingFile = (
            action.CreateOrOverwriteLayer if os.path.exists(self.path)
            else action.CreateOrOverwriteFile)
        res = QgsVectorFileWriter.writeAsVectorFormatV3(
            lay, self.path, QgsProject.instance().transformContext(), opt)
        codes = getattr(QgsVectorFileWriter, "WriterError",
                        QgsVectorFileWriter)
        if res[0] != codes.NoError:
            raise FigureError("err.write")
        out = QgsVectorLayer("%s|layername=%s" % (self.path, opt.layerName),
                             name, "ogr")
        out.setCrs(crs)
        return out


def fill(color, edge=None, width=0.1):
    d = {"color": color, "style": "solid" if color else "no",
         "outline_color": edge or color or "#000000",
         "outline_width": str(width), "joinstyle": "round",
         "outline_style": "solid" if edge else "no"}
    if not color:
        d["color"] = "0,0,0,0"
    return QgsFillSymbol.createSimple(d)


def stroke(color, width, style="solid"):
    return QgsLineSymbol.createSimple(
        {"line_color": color, "line_width": str(width), "line_style": style,
         "joinstyle": "round", "capstyle": "round"})


def dot(color, size):
    return QgsMarkerSymbol.createSimple(
        {"name": "circle", "color": color, "size": str(size),
         "outline_color": "#ffffff", "outline_width": "0.2"})


def text_format(o, size=None, bold=False, halo=False, color="#000000",
                italic=False):
    font = QFont(o["font"])
    font.setBold(bold)
    font.setItalic(italic)
    t = QgsTextFormat()
    t.setFont(font)
    if bold:
        t.setNamedStyle("Bold")
    t.setSize(size or o["size"])
    t.setColor(QColor(color))
    if halo:
        b = QgsTextBufferSettings()
        b.setEnabled(True)
        b.setSize(0.5)
        b.setColor(QColor(255, 255, 255, 215))
        t.setBuffer(b)
    return t


def small(o):
    """Size of the secondary texts: one point less, never under 5."""
    return max(5.0, o["size"] - 1)


def clipped(feats, q, field):
    """Features in the projection of the panel, cut to its extent (so the
    labels fall on the part that is seen)."""
    seen = q.view()
    frame = QgsGeometry.fromRect(seen.buffered(
        0.02 * max(seen.width(), seen.height())))
    cell = q.extent.width() / q.w  # map units per mm
    split = len(geo.lonlat_boxes(seen, q.crs, q.lon)) > 1
    out = []
    for f in feats:
        g = geo.project_polygons(f.geometry(), q.crs, q.lon, q.lat)
        if g.isEmpty():
            continue
        if split:  # the data are cut at 180 degrees: join both halves
            g = QgsGeometry.unaryUnion([g.buffer(cell * 0.02, 1)]).buffer(
                -cell * 0.02, 1)
        thin = g.simplify(cell * 0.04)
        g = geo.valid(g if thin.isEmpty() else thin).intersection(frame)
        g = geo.only_polygons(g)
        if not g.isEmpty():
            out.append((f, g, f[field] if field else ""))
    return out


def globe_layers(q, p, st, c):
    g = geo.Globe(q.lon, q.lat)
    o, crs = p["o"], q.crs
    land, own = [], []
    for f in world.features("countries110"):
        x = g.geometry(f.geometry())
        (own if f["code"] == p["code"] else land).append((x, f[o["lang"]]))
    if not own:
        own = [(g.geometry(p["country"].geometry()),
                p["country"][o["lang"]])]
    here = QgsGeometry.fromPointXY(g.point(QgsPointXY(p["lon"], p["lat"])))
    size = own[0][0].boundingBox()
    mm = q.extent.width() / q.w
    tiny = max(size.width(), size.height()) / mm < 2.5
    return [
        st.add("Globe study area", "MultiPoint", [(here, "")], crs,
               dot(c["mark"], 1.7)) if tiny else None,
        st.add("Globe edge", "MultiPolygon", [(g.disc(), "")], crs,
               fill(None, c["edge"], 0.2)),
        st.add("Globe country", "MultiPolygon", own, crs,
               fill(c["mark"], c["mark"], 0.1)),
        st.add("Globe land", "MultiPolygon", land, crs,
               fill(c["country"], "#ffffff", 0.05)),
        st.add("Globe graticule", "MultiLineString",
               [(g.graticule(), "")], crs, stroke("#c4ccd2", 0.08)),
        st.add("Globe sea", "MultiPolygon", [(g.disc(), "")], crs,
               fill(c["sea"]))]


def locator_layers(q, p, st, c):
    """Country, region and inset panels."""
    o = p["o"]
    lang, title = o["lang"], {"country": "Country map", "inset": "Inset",
                              "region": "Region map"}[q.kind]
    boxes = geo.lonlat_boxes(q.extent, q.crs, q.lon)
    main = next(x for x in p["panels"] if x.kind == "study")
    names = o["names"] and q.kind != "inset"
    mm = q.extent.width() / q.w
    layers = []
    # where the study map is
    view = geo.rect_polygon(main.extent, main.crs, q.crs,
                            angle=main.turn)
    vb = view.boundingBox()
    if max(vb.width(), vb.height()) / mm >= 2.2:
        layers.append(st.add(title + " study box", "MultiPolygon",
                             [(view, "")], q.crs,
                             fill(None, c["mark"], 0.4)))
    else:
        layers.append(st.add(
            title + " study point", "MultiPoint",
            [(QgsGeometry.fromPointXY(vb.center()), "")], q.crs,
            dot(c["mark"], 1.9)))
    lakes = None
    if o["lakes"]:
        big = [(g, "") for _, g, _ in clipped(
            world.features("lakes", boxes), q, None)
            if g.area() > 1.0 * mm * mm]
        lakes = st.add(title + " lakes", "MultiPolygon", big, q.crs,
                       fill(c["sea"], c["line"], 0.05))
    regions = clipped(world.features(
        "regions", boxes, '"code" = ' + world.quoted(p["code"])), q, lang)
    chosen = [(g, t) for f, g, t in regions if f.id() in p["ids"]]
    others = [(g, "") for f, g, t in regions if f.id() not in p["ids"]]
    lab = text_format(o, small(o), halo=True) if names else None
    layers.append(lakes)
    layers.append(st.add(title + " region", "MultiPolygon", chosen, q.crs,
                         fill(c["region"], c["edge"], 0.15),
                         lab if q.kind == "region" else None))
    lands = clipped(world.features("countries", boxes), q, lang)
    if q.kind != "inset":
        layers.append(st.add(title + " regions", "MultiPolygon", others,
                             q.crs, fill(c["country"], "#ffffff", 0.1)))
    least = 25 * mm * mm  # names only where there is room for them
    layers.append(st.add(
        title + " neighbours", "MultiPolygon",
        [(g, t if g.area() > least else "") for f, g, t in lands
         if f["code"] != p["code"]], q.crs,
        fill(c["land"], c["line"], 0.1),
        text_format(o, small(o), halo=True, color="#5a5a5a")
        if names else None))
    layers.append(st.add(
        title + " country", "MultiPolygon",
        [(g, t) for f, g, t in lands if f["code"] == p["code"]], q.crs,
        fill(c["country"], c["edge"], 0.15),
        text_format(o, small(o), bold=True, halo=True)
        if names and q.kind == "country" else None))
    return layers


def study_layers(q, p, st, c, got):
    """Base map of the study area (without the layers of the user)."""
    o = p["o"]
    layers = []
    if got.get("admin") is not None:
        g = QgsGeometry(got["admin"])
        g.transform(geo.transform(geo.WGS84, q.crs))
        layers.append(st.add(
            "Administrative limits", "MultiLineString", [(g, "")], q.crs,
            stroke("#ffffff" if o["base"] == "sat" else c["line"], 0.15,
                   "dash")))
    if o["base"] == "sat":
        sat = QgsRasterLayer(EOX, "EOxCloudless 2016 (CC BY 4.0)", "wms")
        if not sat.isValid():
            raise FigureError("err.sat")
        st.layers.append(sat)
        return layers + [sat]
    mm = q.extent.width() / q.w
    edge = fill(c["land"], c["edge"], 0.12)
    if got.get("land") is not None:
        def flat(polys):
            g = QgsGeometry.fromMultiPolygonXY(polys)
            g.transform(geo.transform(geo.WGS84, q.crs))
            return g
        if o["lakes"] and got["water"]:
            layers.append(st.add("Water", "MultiPolygon",
                                 [(flat(got["water"]), "")], q.crs,
                                 fill(c["sea"], c["edge"], 0.08)))
        if got["land"]:
            layers.append(st.add("Land (OpenStreetMap)", "MultiPolygon",
                                 [(flat([x]), "") for x in got["land"]],
                                 q.crs, edge))
        return layers
    if o["lakes"]:
        layers.append(st.add(
            "Lakes", "MultiPolygon",
            [(g, "") for _, g, _ in clipped(
                world.features("lakes", p["boxes"]), q, None)
             if g.area() > mm * mm], q.crs,
            fill(c["sea"], c["edge"], 0.08)))
    layers.append(st.add(
        "Land (Natural Earth)", "MultiPolygon",
        [(g, "") for _, g, _ in clipped(
            world.features("countries", p["boxes"]), q, None)],
        q.crs, edge))
    return layers


def wants_legend(layer, style, extra=()):
    """A single outline is explained in the caption; points, classes and
    several layers need a legend."""
    if layer is None:
        return False
    if not isinstance(layer, QgsVectorLayer) or extra:
        return True
    if layer.geometryType() == geo.POINT:
        return True
    return (style == "own" and layer.renderer() is not None
            and len(layer.renderer().legendSymbolItems()) > 1)


def study_symbol(layer, c, base):
    halo = "#ffffff" if base == "sat" else None
    kind = layer.geometryType()
    if kind == geo.POLYGON:
        return fill(None, "#ffe100" if halo else c["mark"], 0.45)
    if kind == geo.LINE:
        return stroke("#ffe100" if halo else c["mark"], 0.5)
    return dot(c["mark"], 1.8)


def study_copy(o, st, c):
    """The study area as a layer of the figure, with its own symbol. The
    layer of the user is not touched."""
    layer = o["layer"]
    kind = {geo.POLYGON: "MultiPolygon", geo.LINE: "MultiLineString"}.get(
        layer.geometryType(), "MultiPoint")
    items = []
    for f in (layer.getSelectedFeatures() if o["only_selected"]
              else layer.getFeatures()):
        if not f.hasGeometry() or f.geometry().isEmpty():
            continue
        g = QgsGeometry(f.geometry())
        if g.constGet().hasCurvedSegments():
            g = QgsGeometry(g.constGet().segmentize())
        g.get().dropZValue()
        g.get().dropMValue()
        items.append((g, ""))
    return st.add("Study area", kind, items, layer.crs(),
                  study_symbol(layer, c, o["base"]))


# ----------------------------------------------------------- layout items

def nice(value, steps):
    return max([s for s in steps if s <= value] or [min(steps)])


def place(item, x, y, w, h):
    item.attemptMove(QgsLayoutPoint(x, y, MM))
    item.attemptResize(QgsLayoutSize(w, h, MM))


# Numbers near the corners are left out, they would be cut or overlap
GRID_TEXT = """if(if(@grid_axis='x', abs((@grid_number - %(xc).8f + 540) % 360
- 180) > %(xr).8f, @grid_number < %(y0).8f or @grid_number > %(y1).8f), '',
with_variable('t', round(abs(@grid_number)*3600),
to_string(floor(@t/3600)) || '°' ||
if(@t % 3600 > 0, lpad(to_string(floor((@t % 3600)/60)),2,'0') || '′', '')
|| if(@t % 60 > 0, lpad(to_string(@t % 60),2,'0') || '″', '') ||
if(@t = 0 or @t = 648000, '', if(@grid_axis='x', if(@grid_number<0,'W','E'),
if(@grid_number<0,'S','N')))))"""


def _swapped(q):
    """True if the map is so turned that the meridians cross the sides of
    the frame and the parallels cross the bottom."""
    return abs(math.sin(math.radians(q.turn))) > abs(
        math.cos(math.radians(q.turn)))


def _label_limits(q, o):
    """Range of longitudes and latitudes whose number fits whole."""
    tr = geo.transform(q.crs, geo.WGS84)
    half = (o["size"] - 1) * 0.3528 * 1.9
    x = 0 if q.left else q.w
    low = [tr.transform(q.at(t, 0)) for t in (half, q.w - half)]
    side = [tr.transform(q.at(x, t)) for t in (half, q.h - half)]
    lons, lats = (side, low) if _swapped(q) else (low, side)
    west, east = lons[0].x(), lons[1].x()
    span = (east - west) % 360
    if q.turn and span > 180:  # west is on the right
        span -= 360
    return dict(xc=(west + span / 2 + 180) % 360 - 180, xr=abs(span) / 2,
                y0=min(t.y() for t in lats), y1=max(t.y() for t in lats))


def add_grid(item, q, o):
    back = geo.rect_to(q.extent, q.crs, geo.WGS84)
    wide = geo.lonlat_boxes(q.extent, q.crs, q.lon)
    lon_span = sum(b.width() for b in wide)
    # labels need about 2.6 times their height per character
    per = (o["size"] - 1) * 0.3528 * 5.5
    steps = [s / 3600 for s in (1, 2, 5, 10, 15, 30, 60, 120, 300, 600, 900,
                                1800)] + [1, 2, 5, 10, 15, 20, 30]

    def step(span, mm):
        want = max(2, min(4, int(mm / per)))
        return nice(span / want * 1.15, steps)
    lim, lat_span, across, up = _label_limits(q, o), back.height(), q.w, q.h
    if q.turn:
        lon_span, lat_span = 2 * lim["xr"], lim["y1"] - lim["y0"]
        if _swapped(q):
            across, up = up, across
    ix, iy = step(lon_span, across), step(lat_span, up)
    both = max(ix, iy)
    if lon_span / both >= 2.2 and lat_span / both >= 2.2:
        ix = iy = both
    g = item.grid()
    G = QgsLayoutItemMapGrid
    g.setEnabled(True)
    g.setCrs(geo.WGS84)
    g.setIntervalX(ix)
    g.setIntervalY(iy)
    g.setStyle(qenum(G, "GridStyle", "FrameAnnotationsOnly"))
    g.setFrameStyle(qenum(G, "FrameStyle", "InteriorTicks"))
    g.setFrameWidth(0.9)
    g.setFramePenSize(0.15)
    g.setAnnotationEnabled(True)
    g.setAnnotationFormat(qenum(G, "AnnotationFormat", "CustomFormat"))
    text = GRID_TEXT
    for k, v in lim.items():
        text = text.replace("%%(%s).8f" % k, "%.8f" % v)
    g.setAnnotationExpression(text)
    g.setAnnotationFrameDistance(0.6)
    if hasattr(g, "setAnnotationTextFormat"):
        g.setAnnotationTextFormat(text_format(o, small(o)))
    else:
        font = QFont(o["font"])
        font.setPointSizeF(small(o))
        g.setAnnotationFont(font)
    side = {k: qenum(G, "BorderSide", k)
            for k in ("Left", "Right", "Top", "Bottom")}
    hide = qenum(G, "DisplayMode", "HideAll")
    lats = qenum(G, "DisplayMode", "LatitudeOnly")
    lons = qenum(G, "DisplayMode", "LongitudeOnly")
    if _swapped(q):
        lats, lons = lons, lats
    g.setAnnotationDisplay(lats if q.left else hide, side["Left"])
    g.setAnnotationDisplay(hide if q.left else lats, side["Right"])
    g.setAnnotationDisplay(hide, side["Top"])
    g.setAnnotationDisplay(lons, side["Bottom"])
    out = qenum(G, "AnnotationPosition", "OutsideMapFrame")
    vert = qenum(G, "AnnotationDirection", "Vertical")
    down = qenum(G, "AnnotationDirection", "VerticalDescending")
    horiz = qenum(G, "AnnotationDirection", "Horizontal")
    for k in side:
        g.setAnnotationPosition(out, side[k])
    g.setAnnotationDirection(vert, side["Left"])
    g.setAnnotationDirection(down, side["Right"])
    g.setAnnotationDirection(horiz, side["Bottom"])


def add_map(layout, q, layers, o, c, name):
    item = QgsLayoutItemMap(layout)
    item.setId(name)
    place(item, q.x, q.y, q.w, q.h)
    item.setCrs(q.crs)
    item.setLayers([x for x in layers if x is not None])
    item.setKeepLayerSet(True)
    item.setExtent(q.extent)
    item.setMapRotation(q.turn)
    globe = q.kind == "globe"
    item.setFrameEnabled(not globe)
    item.setFrameStrokeColor(QColor("#000000"))
    item.setFrameStrokeWidth(QgsLayoutMeasurement(0.2, MM))
    item.setBackgroundColor(QColor("#ffffff" if globe else c["sea"]))
    layout.addLayoutItem(item)
    if not globe and (o["coords"] == "all" and q.kind != "inset"
                      or o["coords"] == "main" and q.kind == "study"):
        add_grid(item, q, o)
    return item


# opacity of the white behind the scale bar, the legend and the letters
BACKINGS = {"soft": 150, "white": 255, "none": 0}


def backing(o):
    return QColor(255, 255, 255, BACKINGS[o["backing"]])


def add_letter(layout, text, o, q, corners):
    lab = QgsLayoutItemLabel(layout)
    lab.setText(text)
    size = o["size"] + 1
    if hasattr(lab, "setTextFormat"):
        lab.setTextFormat(text_format(o, size, True))
    else:
        f = QFont(o["font"])
        f.setPointSizeF(size)
        f.setBold(True)
        lab.setFont(f)
    lab.setMarginX(0.5)
    lab.setMarginY(0.3)
    lab.setHAlign(Qt.AlignmentFlag.AlignHCenter)
    lab.setVAlign(Qt.AlignmentFlag.AlignVCenter)
    if q.kind != "globe" and o["backing"] != "none":
        lab.setBackgroundEnabled(True)
        lab.setBackgroundColor(backing(o))
    layout.addLayoutItem(lab)
    lab.adjustSizeToText()
    s = lab.rect()
    w, h = s.width() + 0.6, s.height()
    x, y = corners.place("letter", o["letter_spot"], w, h, 0.1)
    place(lab, x, y, w, h)
    return lab


def ground_km(q):
    """Width on the ground of the middle of the panel."""
    d = QgsDistanceArea()
    d.setSourceCrs(q.crs, QgsProject.instance().transformContext())
    d.setEllipsoid("WGS84")
    m, n = 0.0, 8
    for i in range(n):
        m += d.measureLine(q.at(q.w * i / n, q.h / 2),
                           q.at(q.w * (i + 1) / n, q.h / 2))
    return d.convertLengthMeasurement(
        m, qenum(QgsUnitTypes, "DistanceUnit", "DistanceKilometers"))


class Corners:
    """Puts things in the corners (or the middle of the sides) of a panel.
    Those that share a place are stacked instead of overlapping."""

    ORDER = {"north": ("tl", "tr", "bl", "br"),
             "scale": ("br", "bl", "tr", "tl"),
             "legend": ("bl", "br", "tr", "tl"),
             "letter": ("tl", "tr", "bl", "br")}

    def __init__(self, q, taken=()):
        self.q, self.used, self.taken = q, dict.fromkeys(SPOTS, 0.0), \
            set(taken)

    def reserve(self, spot, height):
        self.used[spot] += height

    def pick(self, kind, spot):
        if spot in SPOTS:
            return spot
        order = self.ORDER[kind]
        return next((s for s in order if s not in self.taken), order[0])

    def place(self, kind, spot, w, h, gap=0.8):
        """(x, y) of the top left corner of a thing of w x h mm."""
        spot, q = self.pick(kind, spot), self.q
        if kind != "letter":  # it is small: others go under or over it
            self.taken.add(spot)
        x = {"l": q.x + gap, "c": q.x + (q.w - w) / 2,
             "r": q.x + q.w - w - gap}[spot[1]]
        off = self.used[spot] + gap
        self.used[spot] += h + gap
        return x, (q.y + off if spot[0] == "t" else q.y + q.h - h - off)


def add_scale(layout, item, q, o, corners, spot):
    """Scale bar with one or two segments, at most a third of the panel."""
    km = ground_km(q)
    if not math.isfinite(km) or km <= 0:
        return None
    top = km * (0.3 if q.kind == "study" else 0.34)
    power = 10 ** math.floor(math.log10(top))
    total = nice(top, [power, 2 * power, 5 * power])
    metres = total < 1
    b = QgsLayoutItemScaleBar(layout)
    b.setStyle("Line Ticks Up" if q.kind != "study" else "Single Box")
    b.setLinkedMap(item)
    unit = qenum(QgsUnitTypes, "DistanceUnit",
                 "DistanceMeters" if metres else "DistanceKilometers")
    b.setUnits(unit)
    # QGIS 3 adds the space before the unit, QGIS 4 does not
    space = " " if Qgis.QGIS_VERSION_INT >= 39900 else ""
    b.setUnitLabel(space + ("m" if metres else "km"))
    b.setMapUnitsPerScaleBarUnit(1.0)
    parts = 2 if q.kind == "study" else 1
    b.setNumberOfSegmentsLeft(0)
    b.setNumberOfSegments(parts)
    b.setUnitsPerSegment((total * 1000 if metres else total) / parts)
    b.setHeight(1.2 if parts == 2 else 0.9)
    b.setLabelBarSpace(0.6)
    b.setBoxContentSpace(0.6)
    fmt = text_format(o, small(o))
    if hasattr(b, "setTextFormat"):
        b.setTextFormat(fmt)
    line = QgsLineSymbol.createSimple({"line_color": "#000000",
                                       "line_width": "0.15"})
    b.setLineSymbol(line)
    b.setBackgroundEnabled(o["backing"] != "none")
    b.setBackgroundColor(backing(o))
    layout.addLayoutItem(b)
    s = b.minimumSize()
    b.attemptResize(s)
    x, y = corners.place("scale", spot, s.width(), s.height())
    b.attemptMove(QgsLayoutPoint(x, y, MM))
    return b


def north_arrow(o):
    """SVG file of the north arrow chosen."""
    path = o["north_file"]
    if path and os.path.exists(path):
        return path
    return os.path.join(HERE, "north", "01_split.svg")


def add_north(layout, item, q, o, corners):
    path = north_arrow(o)
    size = QSvgRenderer(path).defaultSize()
    ratio = (size.width() / size.height()
             if size.width() > 0 and size.height() > 0 else 0.6)
    a = QgsLayoutItemPicture(layout)
    a.setId("North arrow")
    a.setPicturePath(path)
    a.setLinkedMap(item)
    a.setNorthMode(qenum(QgsLayoutItemPicture, "NorthMode", "TrueNorth"))
    layout.addLayoutItem(a)
    # turned, the arrow needs another box to keep its size
    a_, b_ = (abs(f(math.radians(q.turn))) for f in (math.cos, math.sin))
    tall, wide = o["north_size"], o["north_size"] * ratio
    w, h = wide * a_ + tall * b_, wide * b_ + tall * a_
    x, y = corners.place("north", o["north_spot"], w, h, 1.2)
    place(a, x, y, w, h)


def add_legend(layout, item, o, entries, corners):
    leg = QgsLayoutItemLegend(layout)
    leg.setAutoUpdateModel(False)
    leg.setLinkedMap(item)
    root = leg.model().rootGroup()
    root.removeAllChildren()
    for lay, name in entries:
        node = root.addLayer(lay)
        node.setUseLayerName(False)
        node.setName(name)
        node.setCustomProperty("legend/title-label", name)
        n = leg.model().layerLegendNodes(node)
        if len(n) == 1:  # one symbol: its text is the name
            n[0].setUserLabel(name)
    S = getattr(QgsLegendStyle, "Style", QgsLegendStyle)
    for part in (S.Title, S.Group, S.Subgroup, S.SymbolLabel):
        s = leg.style(part)
        fmt = text_format(o, small(o), part == S.Subgroup)
        if hasattr(s, "setTextFormat"):
            s.setTextFormat(fmt)
        else:
            f = QFont(o["font"])
            f.setPointSizeF(small(o))
            s.setFont(f)
        leg.setStyle(part, s)
    sym = leg.style(S.Symbol)
    sym.setMargin(qenum(QgsLegendStyle, "Side", "Top"), 0.4)
    leg.setStyle(S.Symbol, sym)
    leg.setSymbolWidth(4)
    leg.setSymbolHeight(2.2)
    leg.setBoxSpace(0.9)
    leg.setBackgroundEnabled(o["backing"] != "none")
    leg.setBackgroundColor(backing(o))
    layout.addLayoutItem(leg)
    s = QgsLegendRenderer(leg.model(), leg.legendSettings()).minimumSize()
    leg.attemptResize(QgsLayoutSize(s.width(), s.height(), MM))
    x, y = corners.place("legend", o["legend_spot"], s.width(), s.height())
    leg.attemptMove(QgsLayoutPoint(x, y, MM))
    return leg


def letter_marks(o, panels):
    """{id of the panel: its text}. In order from the widest map to the
    closest, the other way round, or those written by the user (an empty
    one leaves its panel without letter)."""
    style = LETTERS[o["letters"]]
    abc = "abcd" if "a" in o["letters"] else "ABCD"
    if o["letter_order"] == "own":
        own = o["own_letters"] or {}
        texts = [own.get(q.kind, "").strip() for q in panels]
    else:
        texts = list(abc[:len(panels)])
        if o["letter_order"] == "close":
            texts.reverse()
    return {id(q): style % t for q, t in zip(panels, texts) if t}


def block(map_item, over):
    """The names of the map are not placed under this item."""
    if over is not None:
        map_item.addLabelBlockingItem(over)


LETTERS = {"(a)": "(%s)", "a": "%s", "(A)": "(%s)", "A": "%s"}


def compose(p, got=None, path=None, name="FigureOne"):
    """(layout, layers). With path, the layers are saved there."""
    got, o = got or {}, p["o"]
    c, st = PALETTES[o["palette"]], Store(path)
    layout = QgsPrintLayout(QgsProject.instance())
    layout.setName(name)
    layout.initializeDefaults()
    page = layout.pageCollection().page(0)
    page.setPageSize(QgsLayoutSize(p["w"], p["h"], MM))
    main = next(q for q in p["panels"] if q.kind == "study")
    lettered = [q for q in p["panels"] if q.kind != "inset"]
    marks = {}
    if o["letters"] != "none" and len(lettered) > 1:
        marks = letter_marks(o, lettered)

    def mark(q, item, corners):
        if id(q) in marks:
            block(item, add_letter(layout, marks[id(q)], o, q, corners))
    corner = o["inset_corner"] if o["template"] == "inset" else ""
    for q in p["panels"]:
        if q.kind == "globe":
            layers = globe_layers(q, p, st, c)
            item = add_map(layout, q, layers, o, c, "Globe")
            mark(q, item, Corners(q))
        elif q.kind != "study":
            layers = locator_layers(q, p, st, c)
            item = add_map(layout, q, layers, o, c, q.kind.capitalize())
            corners = Corners(q)
            mark(q, item, corners)
            if (o["scalebars"] and o["locator_scales"]
                    and q.kind != "inset"):
                v = geo.rect_to(main.view(), main.crs, q.crs)
                e = q.extent
                low = (v.yMinimum() - e.yMinimum()) / e.height() < 0.25
                east = (v.xMaximum() - e.xMinimum()) / e.width() > 0.5
                block(item, add_scale(layout, item, q, o, corners,
                                      "bl" if low and east else "br"))
        else:
            base = study_layers(q, p, st, c, got)
            own = [x for x in o["extra_layers"] if x is not o["layer"]]
            study = o["layer"]
            if (isinstance(study, QgsVectorLayer)
                    and o["study_style"] == "figure"):
                study = study_copy(o, st, c)
            if study is not None:
                own.insert(0, study)
            item = add_map(layout, q, own + base, o, c, "Study area")
            corners = Corners(q, [corner] if corner else ())
            if corner:
                side = next(x for x in p["panels"] if x.kind == "inset")
                corners.reserve(corner, side.h + 1.2)
            mark(q, item, corners)
            if o["north"]:
                add_north(layout, item, q, o, corners)
            if o["scalebars"]:
                block(item, add_scale(layout, item, q, o, corners,
                                      o["scale_spot"]))
            if o["legend"] and study is not None:
                entries = [(study, o["study_name"]
                            or o["layer"].name())]
                entries += [(x, x.name()) for x in own[1:]
                            if isinstance(x, QgsVectorLayer)]
                block(item, add_legend(layout, item, o, entries, corners))
    return layout, st.layers


def sources(p, got=None):
    """Text with the sources of the layers used, for the paper."""
    o, got = p["o"], got or {}
    t = [tr_in(o["lang"], "src.ne")]
    if got.get("land") is not None:
        t.append(tr_in(o["lang"], "src.osm"))
    if got.get("admin") is not None:
        t.append(tr_in(o["lang"], "src.gb") % gb.credit(got["admin_meta"]))
    if o["base"] == "sat":
        t.append(tr_in(o["lang"], "src.eox"))
    return " ".join(t)
