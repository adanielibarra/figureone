"""Small ES/EN translation table (no Qt Linguist), as in Clima-o-rama."""

LANGS = {"es": "Español", "en": "English"}
_lang = "es"


def set_lang(code):
    global _lang
    _lang = code if code in LANGS else "en"


def lang():
    return _lang


def tr_in(code, key):
    entry = STRINGS.get(key)
    return key if entry is None else entry[0 if code == "es" else 1]


def tr(key, *args):
    text = tr_in(_lang, key)
    return text % args if args else text


def default_lang():
    """Saved choice, else the language of QGIS, else English."""
    from qgis.core import QgsSettings
    from qgis.PyQt.QtCore import QLocale
    s = QgsSettings()
    saved = s.value("FigureOne/lang", "")
    if saved in LANGS:
        return saved
    loc = s.value("locale/userLocale", "") or QLocale().name()
    return "es" if str(loc).lower().startswith("es") else "en"


STRINGS = {
    "tab.study": ("Zona", "Area"),
    "tab.figure": ("Figura", "Figure"),
    "tab.layers": ("Capas", "Layers"),
    # area
    "st.none": ("(usar lo que se ve en el mapa de QGIS)",
                "(use the view of the QGIS map)"),
    "st.selected": ("Solo los elementos seleccionados",
                    "Selected features only"),
    "st.name": ("Nombre en la leyenda", "Name in the legend"),
    "st.name_ph": ("Vacío: el nombre de la capa", "Empty: the layer name"),
    "st.country": ("País", "Country"),
    "st.auto": ("Automático", "Automatic"),
    "st.auto_is": ("Automático: %s", "Automatic: %s"),
    "st.margin": ("Margen alrededor", "Margin around it"),
    "st.crs": ("Proyección del mapa principal",
               "Projection of the main map"),
    "st.crs_auto": ("Automática (la de la capa o UTM)",
                    "Automatic (that of the layer, or UTM)"),
    "st.hint": ("Vale una capa de polígonos, líneas, puntos o un ráster. "
                "El país y la región salen solos, aunque la zona esté en "
                "el mar.",
                "Polygons, lines, points or a raster. Country and region "
                "are found automatically, even if the area is at sea."),
    # figure
    "tp.classic": ("Clásico", "Classic"),
    "tp.scales": ("Tres escalas", "Three scales"),
    "tp.long": ("Costa larga", "Long coast"),
    "tp.wide": ("Costa ancha", "Wide coast"),
    "tp.vertical": ("Vertical", "Vertical"),
    "tp.strip": ("Tira", "Strip"),
    "tp.grid": ("Cuadrícula", "Grid"),
    "tp.inset": ("Recuadro", "Inset"),
    "tt.classic": ("Globo y país a un lado, zona grande al otro. Vale para "
                   "casi todo.",
                   "Globe and country on one side, large study area on the "
                   "other. Good for almost everything."),
    "tt.scales": ("País y región a un lado, zona al otro. Cuando la región "
                  "importa.",
                  "Country and region on one side, study area on the other. "
                  "When the region matters."),
    "tt.long": ("Globo, país y región a un lado y la zona alta al otro. "
                "Para zonas alargadas de norte a sur.",
                "Globe, country and region on one side and a tall study area "
                "on the other. For areas that run north to south."),
    "tt.wide": ("Globo, país y región arriba y la zona apaisada abajo. Para "
                "zonas alargadas de este a oeste.",
                "Globe, country and region on top and a wide study area "
                "below. For areas that run east to west."),
    "tt.vertical": ("Globo y país arriba, zona abajo. Pensado para una "
                    "columna.",
                    "Globe and country on top, study area below. Made for "
                    "one column."),
    "tt.strip": ("Globo, país y zona en fila. Ocupa poca página, pero la "
                 "zona sale pequeña.",
                 "Globe, country and study area in a row. Takes little of "
                 "the page, but the study area is small."),
    "tt.grid": ("Globo, país, región y zona del mismo tamaño. Para sitios "
                "poco conocidos.",
                "Globe, country, region and study area of the same size. "
                "For little-known places."),
    "tt.inset": ("La zona ocupa toda la figura, con el país en una esquina.",
                 "The study area fills the figure, with the country in a "
                 "corner."),
    "fg.suits": ("★ El que mejor encaja con la forma de tu zona: %s.",
                 "★ The one that best suits the shape of your area: %s."),
    "fg.corner": ("Esquina del recuadro", "Corner of the inset"),
    "cn.tr": ("Arriba a la derecha", "Top right"),
    "cn.tl": ("Arriba a la izquierda", "Top left"),
    "cn.br": ("Abajo a la derecha", "Bottom right"),
    "cn.bl": ("Abajo a la izquierda", "Bottom left"),
    "fg.width": ("Ancho", "Width"),
    "wd.elsevier1": ("Elsevier, 1 columna (90 mm)",
                     "Elsevier, 1 column (90 mm)"),
    "wd.elsevier15": ("Elsevier, 1,5 columnas (140 mm)",
                      "Elsevier, 1.5 columns (140 mm)"),
    "wd.elsevier2": ("Elsevier, 2 columnas (190 mm)",
                     "Elsevier, 2 columns (190 mm)"),
    "wd.nature1": ("Nature, 1 columna (89 mm)", "Nature, 1 column (89 mm)"),
    "wd.nature2": ("Nature, 2 columnas (183 mm)",
                   "Nature, 2 columns (183 mm)"),
    "wd.custom": ("A medida", "Custom"),
    "fg.height": ("Alto", "Height"),
    "fg.auto": ("Automático", "Automatic"),
    "fg.letters": ("Letras de los paneles", "Panel letters"),
    "fg.coords": ("Coordenadas", "Coordinates"),
    "co.all": ("En todos los mapas", "On all the maps"),
    "co.main": ("Solo en el principal", "Main map only"),
    "co.none": ("Sin coordenadas", "None"),
    "fg.show": ("Mostrar", "Show"),
    "fg.north": ("Norte", "North arrow"),
    "fg.legend": ("Leyenda", "Legend"),
    "fg.names": ("Nombres de países y regiones",
                 "Names of countries and regions"),
    "fg.lang": ("Idioma de la figura", "Language of the figure"),
    "tab.north": ("Norte y escala", "North and scale"),
    "tab.style": ("Estilo", "Style"),
    "fg.template": ("Formato",
                    "Format"),
    "st.country_margin": ("Margen alrededor del país y la región",
                          "Margin around the country and the region"),
    "fg.scale": ("Escala",
                 "Scale bar"),
    "fg.locator_scales": ("Escala también en país y región",
                          "Scale bar on country and region too"),
    "no.arrow": ("Flecha de norte",
                 "North arrow"),
    "no.own": ("Mi propio SVG...",
               "My own SVG..."),
    "no.size": ("Tamaño del norte",
                "Size of the north arrow"),
    "no.spot": ("Posición del norte",
                "Position of the north arrow"),
    "sc.spot": ("Posición de la escala",
                "Position of the scale bar"),
    "le.spot": ("Posición de la leyenda",
                "Position of the legend"),
    "cn.auto": ("Automática",
                "Automatic"),
    "cn.tc": ("Arriba en el centro",
              "Top centre"),
    "cn.bc": ("Abajo en el centro",
              "Bottom centre"),
    "no.hint": ("Si dos elementos van al mismo sitio, se apilan. La leyenda"
                " se pone sola cuando hay puntos o varios símbolos; si la "
                "quitas o la pones tú, se queda como la dejes.",
                "If two elements go to the same place, they are stacked. "
                "The legend appears by itself when there are points or "
                "several symbols; if you switch it, it stays as you leave "
                "it."),
    "bt.cover": ("Portada",
                 "Cover"),
    "ti.0": ("Sitúa la zona para alguien de otro continente.",
             "Locate the area for a reader from another continent."),
    "ti.1": ("Pon latitud y longitud, norte y una escala en kilómetros.",
             "Give latitude and longitude, north and a scale in "
             "kilometres."),
    "ti.2": ("Un solo norte, pequeño. En el globo, ninguno: basta la red"
             " de meridianos.",
             "One small north arrow. None on the globe: the graticule is"
             " enough."),
    "ti.3": ("Los mapas de países o continentes no necesitan escala.",
             "Maps of countries or continents need no scale bar."),
    "ti.4": ("Si usas símbolos o rellenos, explícalos en la leyenda.",
             "If you use symbols or fills, explain them in the legend."),
    "ti.5": ("El título va en el pie de figura, no en el mapa.",
             "The title goes in the caption, not on the map."),
    "ti.6": ("Localizadores sencillos, que no compitan con el mapa "
             "principal.",
             "Keep the locators simple, so they do not compete with the "
             "main map."),
    "ti.7": ("No juntes rojo y verde. Comprueba también que se entiende "
             "en gris.",
             "Do not pair red and green. Check also that it reads well "
             "in greyscale."),
    "ti.8": ("Cita las capas y mira su licencia antes de enviar.",
             "Credit the layers and check their licence before "
             "submitting."),
    "cr.hint": ("Elige tu capa a la izquierda y pulsa «Crear figura»",
                "Choose your layer on the left and press \"Create figure\""),
    # layers
    "ly.base": ("Fondo del mapa principal", "Background of the main map"),
    "bs.osm": ("Costa detallada (OpenStreetMap)",
               "Detailed coast (OpenStreetMap)"),
    "bs.ne": ("Costa general (Natural Earth, sin internet)",
              "General coast (Natural Earth, offline)"),
    "bs.sat": ("Satélite (Sentinel-2, EOxCloudless 2016)",
               "Satellite (Sentinel-2, EOxCloudless 2016)"),
    "ly.lakes": ("Lagos y lagunas", "Lakes and lagoons"),
    "ly.admin": ("Límites administrativos", "Administrative limits"),
    "ad.none": ("Ninguno", "None"),
    "ad.ADM1": ("Nivel 1 (estados, comunidades)",
                "Level 1 (states, provinces)"),
    "ad.ADM2": ("Nivel 2 (municipios en México, provincias en España)",
                "Level 2 (counties, municipalities or similar)"),
    "ad.ADM3": ("Nivel 3 (no existe en todos los países)",
                "Level 3 (not in every country)"),
    "ad.ADM4": ("Nivel 4 (no existe en todos los países)",
                "Level 4 (not in every country)"),
    "ly.extra": ("Añadir las capas visibles de mi proyecto",
                 "Add the visible layers of my project"),
    "ly.hint": ("Todas estas capas tienen licencia que permite publicarlas. "
                "OpenStreetMap, geoBoundaries y EOxCloudless piden que se "
                "cite la fuente: el botón «Copiar fuentes» te da el texto.",
                "The licences of all these layers allow publication. "
                "OpenStreetMap, geoBoundaries and EOxCloudless ask for "
                "credit: the button \"Copy sources\" gives you the text."),
    # style
    "sy.palette": ("Colores", "Colours"),
    "pl.classic": ("Clásico", "Classic"),
    "pl.grey": ("Escala de grises", "Greyscale"),
    "pl.white": ("Blanco con línea roja", "White with red line"),
    "sy.study": ("Zona de estudio", "Study area"),
    "ss.figure": ("Contorno de FigureOne", "FigureOne outline"),
    "ss.own": ("Con el estilo de mi capa", "Style of my layer"),
    "sy.font": ("Letra", "Font"),
    "sy.size": ("Tamaño", "Size"),
    "sy.hint": ("Elsevier recomienda unos 7 puntos a tamaño final.",
                "Elsevier recommends about 7 points at final size."),
    # buttons
    "bt.create": ("Crear figura", "Create figure"),
    "bt.cancel": ("Cancelar", "Cancel"),
    "bt.open": ("Abrir en el compositor de QGIS",
                "Open in the QGIS layout editor"),
    "bt.sources": ("Copiar fuentes", "Copy sources"),
    "bt.export": ("Exportar...", "Export..."),
    "bt.formats": ("Formatos", "Formats"),
    "ms.ready": ("Figura de %s × %s mm. Proyección: %s.",
                 "Figure of %s × %s mm. Projection: %s."),
    "ms.press": ("Para este cambio hay que descargar datos: pulsa "
                 "«Crear figura».",
                 "This change needs a download: press \"Create figure\"."),
    "ms.copied": ("Fuentes copiadas. Pégalas en tu manuscrito:\n%s",
                  "Sources copied. Paste them in your manuscript:\n%s"),
    "ms.saved": ("Guardado: %s", "Saved: %s"),
    "ms.opened": ("Composición «%s» creada. Las capas están en %s",
                  "Layout \"%s\" created. Its layers are in %s"),
    "ms.canceled": ("Descarga cancelada.", "Download cancelled."),
    "dl.export": ("Carpeta y nombre de la figura",
                  "Folder and name of the figure"),
    "tab.tips": ("Tips",
                 "Tips"),
    "ti.title": ("Criterios cartográficos para mapas de área de "
                 "estudio",
                 "Cartographic guidelines for study area maps"),
    "ti.head": ("Recomendaciones generales. Prevalecen las normas de "
                "cada revista.",
                "General recommendations. The rules of each journal "
                "prevail."),
    "st.layer": ("Zona de estudio (una capa o la vista del mapa)",
                 "Study area (a layer or the map view)"),
    "ui.required": ("Obligatorio",
                    "Required"),
    "wt.wait": ("Espera, por favor",
                "Please wait"),
    "ms.down": ("Descargando las capas del mapa...",
                "Downloading the map layers..."),
    "wt.draw": ("Dibujando la figura...",
                "Drawing the figure..."),
    "wt.export": ("Exportando la figura...",
                  "Exporting the figure..."),
    "wt.open": ("Preparando la composición...",
                "Preparing the layout..."),
    "err.no_format": ("Marca al menos un formato para exportar.",
                      "Tick at least one format to export."),
    "lp.spot": ("Posición de las letras (a), (b), (c)",
                "Position of the letters (a), (b), (c)"),
    "bk.title": ("Fondo de la escala, la leyenda y las letras",
                 "Background of the scale bar, the legend and the "
                 "letters"),
    "bk.soft": ("Blanco translúcido",
                "Translucent white"),
    "bk.white": ("Blanco",
                 "White"),
    "bk.none": ("Sin fondo",
                "None"),
    "rt.title": ("Girar el mapa principal",
                 "Turn the main map"),
    "rt.align": ("Alinear con la zona",
                 "Align with the area"),
    "rt.north": ("Norte arriba",
                 "North up"),
    "rt.align_tip": ("Deja el lado largo de la zona vertical u horizontal,"
                     " lo que pida menos giro.",
                     "Leaves the long side of the area upright or level, "
                     "whichever needs the smaller turn."),
    "rt.left": ("Girar 5° a la izquierda",
                "Turn 5° to the left"),
    "rt.right": ("Girar 5° a la derecha",
                 "Turn 5° to the right"),
    "rt.none": ("La zona no tiene un lado claramente más largo, o ya "
                "está alineada.",
                "The area has no side clearly longer, or it is "
                "already aligned."),
    "warn.turned": ("El mapa principal está girado y no lleva flecha de "
                    "norte: ponla en la pestaña Figura.",
                    "The main map is turned and has no north arrow: add "
                    "it in the Figure tab."),
    "fg.show_letters": ("Letras (a), (b), (c)",
                        "Letters (a), (b), (c)"),
    "lo.title": ("Orden de las letras",
                 "Order of the letters"),
    "lo.wide": ("De lo general a lo particular",
                "From general to particular"),
    "lo.close": ("De lo particular a lo general",
                 "From particular to general"),
    "lo.own": ("Las escribo yo",
               "I write them"),
    "lo.hint": ("Deja una casilla vacía para quitar la letra de ese "
                "mapa.",
                "Leave a box empty to remove the letter of that map."),
    "pn.globe": ("Globo",
                 "Globe"),
    "pn.country": ("País",
                   "Country"),
    "pn.region": ("Región",
                  "Region"),
    "pn.study": ("Zona",
                 "Area"),
    "ti.9": ("Ordena los mapas como se lee, de izquierda a derecha"
             " y de arriba abajo.",
             "Arrange the maps in reading order, left to right and"
             " top to bottom."),
    # warnings
    "warn.osm_big": ("La zona es muy grande para la costa detallada: se usa "
                     "la de Natural Earth, que a esa escala basta.",
                     "The area is too large for the detailed coast: Natural "
                     "Earth is used, which is enough at that scale."),
    "warn.osm_fail": ("No se pudo descargar la costa detallada (%s). La "
                      "figura lleva la de Natural Earth, que es muy basta "
                      "para una zona pequeña: vuelve a intentarlo.",
                      "The detailed coast could not be downloaded (%s). The "
                      "figure has that of Natural Earth, which is very "
                      "coarse for a small area: try again."),
    "warn.gb_fail": ("No se pudieron descargar los límites de "
                     "geoBoundaries (%s). Puede que ese nivel no exista en "
                     "este país.",
                     "The limits of geoBoundaries could not be downloaded "
                     "(%s). This level may not exist in this country."),
    "warn.disputed": ("En los mapas aparecen territorios que Natural Earth "
                      "marca como reclamados por más de un país: %s. Se "
                      "dibuja quien los controla de hecho. Compruébalo con "
                      "las normas de la revista.",
                      "The maps show territories that Natural Earth marks as "
                      "claimed by more than one country: %s. They are drawn "
                      "by de facto control. Check the rules of the "
                      "journal."),
    "warn.licence": ("La capa «%s» parece de un servicio comercial (Google, "
                     "Bing u otro). Puede que no te dejen publicarla.",
                     "The layer \"%s\" seems to be from a commercial service "
                     "(Google, Bing or other). You may not be allowed to "
                     "publish it."),
    # errors
    "err.no_study": ("Elige una capa o abre un mapa en QGIS.",
                     "Choose a layer or open a map in QGIS."),
    "err.no_crs": ("La capa no tiene un sistema de coordenadas válido, o no "
                   "es el suyo. Revísalo en sus propiedades.",
                   "The layer has no valid coordinate system, or it is not "
                   "the right one. Check its properties."),
    "err.empty": ("La capa no tiene elementos (o no hay ninguno "
                  "seleccionado).",
                  "The layer has no features (or none is selected)."),
    "err.no_country": ("No se encuentra el país. Elígelo en la pestaña "
                       "Zona.",
                       "The country was not found. Choose it in the Area "
                       "tab."),
    "err.no_region": ("La zona no está en ese país: usa una plantilla sin "
                      "región o cambia el país.",
                      "The area is not in that country: use a template "
                      "without region or change the country."),
    "err.low": ("El alto es demasiado pequeño para esta plantilla.",
                "The height is too small for this template."),
    "err.sat": ("No se pudo abrir el fondo de satélite.",
                "The satellite background could not be opened."),
    "err.write": ("No se pudo escribir el archivo. ¿Está abierto en otro "
                  "programa?",
                  "The file could not be written. Is it open in another "
                  "program?"),
    "err.other": ("Error: %s", "Error: %s"),
    # sources (language of the figure)
    "src.ne": ("Países, regiones y lagos: Natural Earth.",
               "Countries, regions and lakes: Natural Earth."),
    "src.osm": ("Línea de costa: © colaboradores de OpenStreetMap (ODbL).",
                "Coastline: © OpenStreetMap contributors (ODbL)."),
    "src.gb": ("Límites administrativos: geoBoundaries (%s).",
               "Administrative boundaries: geoBoundaries (%s)."),
    "src.eox": ("Imagen de satélite: EOxCloudless "
                "https://cloudless.eox.at by EOX IT Services GmbH (Contains "
                "modified Copernicus Sentinel data 2016 & 2017), CC BY 4.0.",
                "Satellite image: EOxCloudless https://cloudless.eox.at by "
                "EOX IT Services GmbH (Contains modified Copernicus Sentinel "
                "data 2016 & 2017), CC BY 4.0."),
    # credits
    "cr.present": ("UNIVERSIDAD AUTÓNOMA DE TAMAULIPAS\n"
                   "FACULTAD DE INGENIERÍA Y CIENCIAS\npresentan",
                   "UNIVERSIDAD AUTÓNOMA DE TAMAULIPAS\n"
                   "FACULTAD DE INGENIERÍA Y CIENCIAS\npresent"),
    "cr.tagline": ("LA FIGURA 1 DE TU PAPER", "FIGURE 1 OF YOUR PAPER"),
    "cr.by": ("DIRIGIDO POR", "DIRECTED BY"),
    "cr.data": ("CON LAS CAPAS DE", "WITH THE LAYERS OF"),
    "cr.all": ("Todos sus plugins de QGIS", "All his QGIS plugins"),
}
