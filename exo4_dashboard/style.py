"""Couleurs, libellés en français et CSS du tableau de bord."""

BLEU_FONCE = "#2a3f66"
BLEU = "#4b71b6"
BLEU_CLAIR = "#a6bde3"
TURQUOISE = "#3bbac9"
TEXTE = "#242d40"
GRIS = "#495366"
GRIS_CLAIR = "#b8c0cc"
GRILLE = "#dfe4ec"
FOND_BLOC = "#f5f7fb"

JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet",
        "août", "septembre", "octobre", "novembre", "décembre"]

PAIEMENTS = {
    "Credit card": "Carte bancaire",
    "Flex Fare trip": "Flex Fare",
    "Cash": "Espèces",
    "Dispute": "Litige",
    "No charge": "Course gratuite",
    "Unknown": "Inconnu",
    "Voided trip": "Course annulée",
}
ARRONDISSEMENTS = {
    "Manhattan": "Manhattan",
    "Brooklyn": "Brooklyn",
    "Queens": "Queens",
    "Bronx": "Bronx",
    "Staten Island": "Staten Island",
    "EWR": "Newark (EWR)",
    "Unknown": "Inconnu",
    "N/A": "Hors New York",
}
TYPES_ZONE = {"Yellow Zone": "Yellow Zone", "Boro Zone": "Boro Zone", "Airports": "Aéroports", "EWR": "Aéroports"}


def fr(x, decimales=0):
    """3670075 -> '3 670 075', 27.354 -> '27,35'."""
    texte = f"{x:,.{decimales}f}"
    return texte.replace(",", " ").replace(".", ",")


CSS = f"""
<style>
.block-container {{padding-top: 2.2rem; max-width: 1320px;}}

/* deux blocs côte à côte gardent la même hauteur */
[data-testid="stHorizontalBlock"] {{align-items: stretch;}}
[data-testid="stColumn"] > [data-testid="stVerticalBlock"] {{height: 100%;}}
[data-testid="stColumn"] [data-testid="stLayoutWrapper"]:has(> [class*="st-key-bloc_"]) {{flex: 1;}}

[class*="st-key-bloc_"] {{background: {FOND_BLOC}; border-radius: 18px; padding: 22px 24px 16px; height: 100%;}}
[class*="st-key-bloc_"] > div:last-child {{margin-top: auto;}}

h1 {{font-weight: 700; letter-spacing: -0.01em;}}
h3 {{font-size: 1.12rem !important; font-weight: 600 !important; padding-bottom: 0 !important;}}
.sous-titre {{color: {GRIS}; font-size: 0.9rem; line-height: 1.45; margin: -0.4rem 0 0.1rem 0;}}
.chapeau {{color: {TEXTE}; font-size: 1.05rem; max-width: 64rem; margin-bottom: 0.2rem;}}
.filtres-actifs, .source {{color: {GRIS}; font-size: 0.9rem;}}
.source {{font-size: 0.8rem;}}
.aide-petit-ecran {{display: none;}}

[data-testid="stSidebar"] .stButton button {{border: none; background: #dbe3ef; color: {TEXTE};}}
[data-testid="stSidebar"] .stButton button:hover {{background: {BLEU_CLAIR}; color: {TEXTE};}}

/* Responsive : on regarde la largeur de la zone principale (container query) et pas celle de
   l'écran, parce que la barre latérale ouverte prend déjà 300 px. */
[data-testid="stMainBlockContainer"] {{container-type: inline-size;}}

/* en dessous de 900 px, les blocs côte à côte passent l'un sous l'autre */
@container (max-width: 900px) {{
  [data-testid="stHorizontalBlock"] {{flex-wrap: wrap; row-gap: 1rem;}}
  [data-testid="stColumn"] {{flex: 1 1 100% !important; width: 100% !important;}}
}}

/* la semaine type a 24 colonnes : sur petit écran elle défile à l'horizontale au lieu d'être écrasée */
@container (max-width: 860px) {{
  .st-key-bloc_semaine [data-testid="stElementContainer"]:has([data-testid="stPlotlyChart"]) {{overflow-x: auto;}}
  .st-key-bloc_semaine [data-testid="stElementContainer"]:has([data-testid="stPlotlyChart"])
    > [data-testid="stFullScreenFrame"] {{min-width: 820px;}}
  .aide-petit-ecran {{display: inline;}}
}}

/* téléphone : moins de marges, titres plus petits */
@container (max-width: 560px) {{
  h1 {{font-size: 1.55rem !important; line-height: 1.25 !important;}}
  .chapeau {{font-size: 0.95rem;}}
  [class*="st-key-bloc_"] {{padding: 16px 14px 10px; border-radius: 14px;}}
  h3 {{font-size: 1.02rem !important;}}
}}
@media (max-width: 640px) {{
  .block-container {{padding: 1.2rem 0.9rem 2rem;}}
}}
</style>
"""
