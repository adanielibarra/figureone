"""PNG, TIFF, PDF and SVG at the exact size of the figure."""

import os

from osgeo import gdal
from qgis.core import QgsLayoutExporter, QgsRenderContext

from .compat import qenum
from .figure import FigureError


def _check(code):
    if code != qenum(QgsLayoutExporter, "ExportResult", "Success"):
        raise FigureError("err.write")


def export(layout, folder, name, formats, dpi):
    """List of the files written."""
    layout.renderContext().setDpi(dpi)
    ex, done = QgsLayoutExporter(layout), []
    base = os.path.join(folder, name)
    if "png" in formats or "tif" in formats:
        s = QgsLayoutExporter.ImageExportSettings()
        s.dpi = dpi
        s.generateWorldFile = False
        s.exportMetadata = False
        png = base + (".png" if "png" in formats else "_tmp.png")
        _check(ex.exportToImage(png, s))
        if "png" in formats:
            done.append(png)
        if "tif" in formats:
            src = gdal.Open(png)
            # no alpha channel (many journals reject it), LZW, real dpi
            out = gdal.Translate(
                base + ".tif", src, format="GTiff", bandList=[1, 2, 3],
                creationOptions=["COMPRESS=LZW", "PREDICTOR=2",
                                 "PHOTOMETRIC=RGB", "PROFILE=BASELINE"],
                metadataOptions=["TIFFTAG_XRESOLUTION=%d" % dpi,
                                 "TIFFTAG_YRESOLUTION=%d" % dpi,
                                 "TIFFTAG_RESOLUTIONUNIT=2"])
            if out is None:
                raise FigureError("err.write")
            out = src = None
            done.append(base + ".tif")
        for extra in (base + "_tmp.png", base + ".tif.aux.xml",
                      png + ".aux.xml"):
            if os.path.exists(extra):
                os.remove(extra)
    if "pdf" in formats:
        s = QgsLayoutExporter.PdfExportSettings()
        s.dpi = dpi
        s.textRenderFormat = qenum(QgsRenderContext, "TextRenderFormat",
                                   "TextFormatAlwaysText")
        s.writeGeoPdf = False
        _check(ex.exportToPdf(base + ".pdf", s))
        done.append(base + ".pdf")
    if "svg" in formats:
        s = QgsLayoutExporter.SvgExportSettings()
        s.dpi = dpi
        _check(ex.exportToSvg(base + ".svg", s))
        done.append(base + ".svg")
    return done
