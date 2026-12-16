def classFactory(iface):  # noqa: N802 (QGIS API name)
    from .plugin import FigureOnePlugin
    return FigureOnePlugin(iface)
