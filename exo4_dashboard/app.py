"""Exercice 4 : tableau de bord des courses de taxis jaunes de New York.

Lancement : uv run streamlit run app.py
"""
import calendar

import streamlit as st

import charts
import database as db
from style import ARRONDISSEMENTS, CSS, JOURS, MOIS, PAIEMENTS, TURQUOISE, TYPES_ZONE, fr

PERIODES = {"Tous les jours": [1, 2, 3, 4, 5, 6, 7], "Lundi à vendredi": [1, 2, 3, 4, 5],
            "Samedi et dimanche": [6, 7]}
CLES_FILTRES = ["dates", "periode", "heures", "arr", "paie"]


def reinitialiser():
    for cle in CLES_FILTRES:
        st.session_state.pop(cle, None)


def bloc(cle, titre, sous_titre):
    """Un bloc du tableau de bord : titre, phrase de lecture, puis le graphique."""
    conteneur = st.container(key=f"bloc_{cle}")
    conteneur.markdown(f"### {titre}")
    conteneur.markdown(f'<p class="sous-titre">{sous_titre}</p>', unsafe_allow_html=True)
    return conteneur


def afficher(conteneur, fig, cle=None):
    """Avec une clé, un clic sur le graphique relance la page pour filtrer."""
    options = {"displaylogo": False, "displayModeBar": False}
    if cle:
        conteneur.plotly_chart(fig, width="stretch", config=options, key=cle,
                               on_select="rerun", selection_mode="points")
    else:
        conteneur.plotly_chart(fig, width="stretch", config=options)


def appliquer_clics():
    """Transforme un clic sur un graphique en filtre.

    Streamlit refuse qu'on change un filtre déjà affiché, donc on le fait avant la barre latérale.
    """
    def point(cle):
        etat = st.session_state.get(cle)
        if etat and etat["selection"]["points"]:
            del st.session_state[cle]
            return etat["selection"]["points"][0]
        return None

    clic = point("clic_jours")
    if clic and "mois" in st.session_state:
        jour = st.session_state["mois"].replace(day=int(clic["x"]))
        st.session_state["dates"] = (jour, jour)
    clic = point("clic_prix")
    if clic:
        st.session_state["arr"] = [a for a, nom in ARRONDISSEMENTS.items() if nom == clic["y"]]
    clic = point("clic_semaine")
    if clic:
        heure = int(clic["x"].split()[0])
        st.session_state["heures"] = (heure, heure)


st.set_page_config(page_title="Taxis jaunes de New York", layout="wide")
st.markdown(CSS, unsafe_allow_html=True)
appliquer_clics()

# ------------------------------------------------------------------ filtres
liste_arr = db.arrondissements()
paiements = {i: PAIEMENTS.get(d, d) for i, d in db.types_paiement().items()}

with st.sidebar:
    st.markdown("### Filtres")
    mois_dispo = db.mois_disponibles()
    mois = st.selectbox("Mois", mois_dispo, index=len(mois_dispo) - 1, key="mois", on_change=reinitialiser,
                        format_func=lambda d: f"{MOIS[d.month - 1]} {d.year}")
    fin_mois = mois.replace(day=calendar.monthrange(mois.year, mois.month)[1])
    dates = st.slider("Dates", min_value=mois, max_value=fin_mois, value=(mois, fin_mois),
                      format="DD/MM", key="dates")
    periode = st.radio("Jours", list(PERIODES), key="periode")
    heures = st.slider("Heures de prise en charge", 0, 23, (0, 23), format="%d h", key="heures")
    choix_arr = st.multiselect("Arrondissement de départ", liste_arr, placeholder="Tous", key="arr",
                               format_func=lambda a: ARRONDISSEMENTS.get(a, a))
    choix_paie = st.multiselect("Moyen de paiement", list(paiements), placeholder="Tous", key="paie",
                                format_func=lambda i: paiements[i])
    st.caption("Un filtre vide garde toutes les valeurs. Un clic sur un jour, une case de la semaine "
               "type ou un arrondissement filtre aussi la page.")
    st.button("Réinitialiser les filtres", on_click=reinitialiser, width="stretch")

filtres = {
    "debut": dates[0],
    "fin": dates[1],
    "arrondissements": choix_arr or liste_arr,
    "h_min": heures[0],
    "h_max": heures[1],
    "jours": PERIODES[periode],
    "paiements": choix_paie or list(paiements),
}

# ------------------------------------------------------------------ en-tête
nom_mois = MOIS[mois.month - 1]
st.title(f"Courses de taxis jaunes à New York, {nom_mois} {mois.year}")
total = db.resume(filtres)
if total["n"] == 0:
    st.warning("Aucune course ne correspond à ces filtres.")
    st.stop()

actifs = []
if dates != (mois, fin_mois):
    actifs.append(f"du {dates[0].day} au {dates[1].day} {nom_mois}" if dates[0] != dates[1]
                  else f"le {dates[0].day} {nom_mois}")
if periode != "Tous les jours":
    actifs.append(periode.lower())
if heures != (0, 23):
    actifs.append(f"de {heures[0]} h à {heures[1]} h 59")
if choix_arr:
    actifs.append("départ " + ", ".join(ARRONDISSEMENTS[a] for a in choix_arr))
if choix_paie:
    actifs.append(", ".join(paiements[i] for i in choix_paie))

st.markdown(f'<p class="chapeau">{fr(total["n"])} courses pour {fr(total["total"] / 1e6, 1)} millions de '
            f'dollars payés. Une course coûte en moyenne {fr(total["prix"], 2)} $ et parcourt '
            f'{fr(total["distance"], 1)} miles.</p>', unsafe_allow_html=True)
if actifs:
    ligne = "Filtres : " + " ; ".join(actifs)
else:
    ligne = "Survolez ou touchez un graphique pour lire les valeurs. Un clic sur une légende masque la série."
st.markdown(f'<p class="filtres-actifs">{ligne}</p>', unsafe_allow_html=True)

# ------------------------------------------------------------------ heures et paiements
gauche, droite = st.columns([7, 5], gap="medium")

df = db.par_heure(filtres)
texte = "Moyenne de courses par jour, selon l'heure de prise en charge."
semaine = df[~df["is_weekend"]]
if not semaine.empty:
    pic = semaine.loc[semaine["par_jour"].idxmax()]
    texte += f" Du lundi au vendredi, le pic tombe à {int(pic['heure'])} h avec {fr(pic['par_jour'])} courses."
with gauche:
    afficher(bloc("heures", "Courses selon l'heure", texte), charts.courbe_heures(df))

df = db.par_paiement(filtres)
df["libelle"] = df["description"].map(PAIEMENTS)
df["part"] = 100 * df["n"] / df["n"].sum()
texte = "Part des courses, en pourcentage."
flex = df[df["libelle"] == "Flex Fare"]
if not flex.empty:
    texte += (f" Les courses <b style='color:{TURQUOISE}'>Flex Fare</b> ({fr(flex['part'].iloc[0], 1)} %) "
              "arrivent sans tarif, sans nombre de passagers ni surcharges.")
with droite:
    afficher(bloc("paiement", "Moyens de paiement", texte), charts.barres_paiements(df))

# ------------------------------------------------------------------ jours du mois
df = db.par_jour(filtres)
haut, bas = df.loc[df["n"].idxmax()], df.loc[df["n"].idxmin()]
texte = (f"Nombre de courses par jour. Le plus haut : {haut['day_name']} {haut['jour'].day} "
         f"({fr(haut['n'])} courses). Le plus bas : {bas['day_name']} {bas['jour'].day} ({fr(bas['n'])}). "
         "Cliquez sur une barre pour ne garder que ce jour.")
afficher(bloc("jours", "Courses par jour du mois", texte),
         charts.barres_jours(df, nom_mois, fin_mois.day), cle="clic_jours")

# ------------------------------------------------------------------ semaine type
conteneur = bloc("semaine", "Semaine type", "Une case croise un jour de la semaine et une heure de prise "
                 "en charge. Cliquez sur une case pour ne garder que cette heure.")
mesure = conteneur.radio("Mesure", list(charts.MESURES), horizontal=True, label_visibility="collapsed",
                         key="mesure")
fig, extreme = charts.carte_semaine(db.par_jour_et_heure(filtres), mesure)
colonne, unite, _, sens = charts.MESURES[mesure]
quand = f"le {JOURS[int(extreme['jour']) - 1]} à {int(extreme['heure'])} h"
if sens == "max":
    decimales = 0 if colonne == "courses" else 2
    note = f"Valeur la plus haute, encadrée : {quand}, {fr(extreme[colonne], decimales)} {unite}."
else:
    note = f"Créneau le plus lent, encadré : {quand}, {fr(extreme[colonne], 1)} km/h."
note += ' <span class="aide-petit-ecran">Faites glisser la carte pour voir les autres heures.</span>'
conteneur.markdown(f'<p class="sous-titre">{note}</p>', unsafe_allow_html=True)
afficher(conteneur, fig, cle="clic_semaine")

# ------------------------------------------------------------------ prix et destinations
gauche, droite = st.columns([7, 5], gap="medium")

df = db.par_lieu_depart(filtres)
df = df[df["type_zone"].isin(TYPES_ZONE)].copy()
df["type_zone"] = df["type_zone"].map(TYPES_ZONE)
df["arrondissement"] = df["arrondissement"].map(ARRONDISSEMENTS)
df = df.groupby(["arrondissement", "type_zone"], as_index=False)[["total", "miles", "n"]].sum()
df["prix"] = df["total"] / df["n"]
df["distance"] = df["miles"] / df["n"]
texte = ("Montant moyen payé par course, selon l'arrondissement et le type de zone de départ "
         "(sous-dimension <code>dim_service_zone</code>). Cliquez sur une barre pour filtrer l'arrondissement.")
with gauche:
    afficher(bloc("prix", "Prix moyen selon le lieu de départ", texte), charts.barres_prix(df), cle="clic_prix")

df = db.par_destination(filtres)
principaux = ["Manhattan", "Brooklyn", "Queens", "Bronx"]
departs = [a for a in principaux if a in set(df["depart"])]
df = df[df["depart"].isin(departs)].copy()
df["arrivee"] = df["arrivee"].where(df["arrivee"].isin(principaux), "Autres")
df = df.groupby(["depart", "arrivee"], as_index=False)["n"].sum()
df["part"] = 100 * df["n"] / df.groupby("depart")["n"].transform("sum")
texte = ("Destination des courses, en pourcentage des départs de l'arrondissement. Autres : Staten Island, "
         "Newark et zones inconnues.")
with droite:
    afficher(bloc("destinations", "Destination selon le départ", texte), charts.barres_destinations(df, departs))

# ------------------------------------------------------------------ zones de départ
df = db.zones_principales(filtres)
df["arrondissement"] = df["arrondissement"].map(ARRONDISSEMENTS)
df[["prix_moyen", "distance_moyenne"]] = df[["prix_moyen", "distance_moyenne"]].round(2)
df["part"] = df["courses"] / total["n"]
conteneur = bloc("zones", "Zones de départ les plus fréquentes",
                 "Les 20 zones qui comptent le plus de prises en charge. Cliquez sur un en-tête pour trier.")
conteneur.dataframe(
    df[["zone", "arrondissement", "courses", "part", "prix_moyen", "distance_moyenne"]],
    hide_index=True, width="stretch", height=36 * (len(df) + 1) + 2,
    column_config={
        "zone": st.column_config.TextColumn("Zone"),
        "arrondissement": st.column_config.TextColumn("Arrondissement"),
        "courses": st.column_config.NumberColumn("Courses", format="localized"),
        "part": st.column_config.ProgressColumn("Part des courses", format="percent", min_value=0,
                                                max_value=float(df["part"].max())),
        "prix_moyen": st.column_config.NumberColumn("Dollars par course", format="localized"),
        "distance_moyenne": st.column_config.NumberColumn("Miles par course", format="localized"),
    })

st.markdown('<p class="source">Source : TLC Trip Record Data, courses de taxis jaunes, data warehouse '
            "PostgreSQL de l'exercice 3. Courses prises en charge dans le mois choisi, sans montant négatif "
            "ni course déclarée sans passager.</p>", unsafe_allow_html=True)
