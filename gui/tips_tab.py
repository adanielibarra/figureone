"""Last tab: what journals and cartographers say about study area maps."""

import html

from qgis.PyQt.QtWidgets import QTextBrowser

from ..core.i18n import tr

LINKS = {
    "fws": ("Freshwater Science",
            "https://www.journals.uchicago.edu/journals/fws/prep-figures"),
    "gsa": ("Geological Society of America",
            "https://www.geosociety.org/GSA/GSA/Pubs/"
            "figure-guidelines.aspx"),
    "esri_n": ("Esri (Buckley)",
               "https://www.esri.com/arcgis-blog/products/product/mapping/"
               "does-every-map-need-a-north-arrow-and-scale-bar"),
    "esri_l": ("Esri (Smith)",
               "https://www.esri.com/arcgis-blog/products/arcgis-pro/"
               "mapping/locator-maps"),
    "jpa": ("JPA (Elsevier)",
            "https://legacyfileshare.elsevier.com/promis_misc/"
            "JPA%20Figure%20Requirements.pdf"),
    "nat": ("Nature Reviews",
            "https://www.nature.com/documents/natrev-artworkguide.pdf"),
    "pet": ("Peterson & Zhang",
            "https://www.researchgate.net/publication/398696859_Common_"
            "Trends_and_Pitfalls_in_Maps_Submitted_to_an_Academic_Journal")}
# sources of each tip (texts ti.0, ti.1... of i18n)
TIPS = ('fws', 'gsa', 'fws esri_n', 'fws', 'fws', 'pet', 'esri_l', 'fws', '', 'jpa nat')


class TipsTab(QTextBrowser):
    def __init__(self):
        super().__init__()
        self.setOpenExternalLinks(True)
        self.retranslate()

    def retranslate(self):
        e, items = html.escape, []
        for i, keys in enumerate(TIPS):
            src = ", ".join('<a href="%s">%s</a>' % (LINKS[k][1],
                                                     e(LINKS[k][0]))
                            for k in keys.split())
            items.append("<p><b>%d.</b> %s%s</p>" % (
                i + 1, e(tr("ti.%d" % i)),
                "<br><small>%s</small>" % src if src else ""))
        self.setHtml("<h3>%s</h3><p><i>%s</i></p>%s" % (
            e(tr("ti.title")), e(tr("ti.head")), "".join(items)))
