"""Graphiques Plotly du tableau de bord : une fonction par graphique."""
import plotly.graph_objects as go

from style import (BLEU, BLEU_CLAIR, BLEU_FONCE, GRILLE, GRIS, GRIS_CLAIR, JOURS, TEXTE, TURQUOISE,
                   fr)

SEMAINE = [(False, "Lundi à vendredi", BLEU_FONCE), (True, "Samedi et dimanche", TURQUOISE)]

# Mesures proposées dans la carte « semaine type » : colonne, unité, format, case à encadrer
MESURES = {
    "Courses par jour": ("courses", "courses", ",.0f", "max"),
    "Prix moyen": ("prix", "$", ",.2f", "max"),
    "Vitesse moyenne": ("vitesse", "km/h", ",.1f", "min"),
}


def mise_en_forme(fig, hauteur=340, legende=True, marge_haut=44):
    """Style commun : légende en haut à gauche, axe des valeurs à droite, nombres à la française."""
    fig.update_layout(
        height=hauteur,
        margin=dict(l=12, r=0, t=marge_haut if legende else 8, b=0),
        font=dict(family="Montserrat, sans-serif", size=13, color=TEXTE),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        separators=", ",
        showlegend=legende,
        legend=dict(orientation="h", xref="container", x=0, xanchor="left", yref="container", y=1,
                    yanchor="top", traceorder="normal", itemdoubleclick="toggleothers"),
        hoverlabel=dict(bgcolor="white", bordercolor=GRILLE, align="left",
                        font=dict(family="Montserrat, sans-serif", size=13, color=TEXTE)),
        dragmode=False,
    )
    fig.update_xaxes(showgrid=False, linecolor=TEXTE, ticks="", fixedrange=True)
    fig.update_yaxes(gridcolor=GRILLE, zeroline=False, ticks="", side="right", fixedrange=True,
                     tickformat=",.0f", rangemode="tozero")
    return fig


def courbe_heures(df):
    fig = mise_en_forme(go.Figure())
    heures = [f"{h} h" for h in range(24)]
    for weekend, nom, couleur in SEMAINE:
        serie = df[df["is_weekend"] == weekend]
        fig.add_trace(go.Scatter(
            x=[f"{h} h" for h in serie["heure"]], y=serie["par_jour"], name=nom, mode="lines",
            line=dict(color=couleur, width=3),
            hovertemplate="%{y:,.0f} courses par jour<extra>" + nom + "</extra>"))
    fig.update_layout(hovermode="x unified")
    fig.update_xaxes(type="category", categoryorder="array", categoryarray=heures, tickvals=heures[::3],
                     showspikes=True, spikemode="across", spikethickness=1, spikecolor=GRIS_CLAIR,
                     spikedash="solid")
    return fig


def barres_paiements(df):
    fig = mise_en_forme(go.Figure(), legende=False)
    fig.add_trace(go.Bar(
        y=df["libelle"], x=df["part"], orientation="h",
        marker_color=[TURQUOISE if lib == "Flex Fare" else BLEU_FONCE for lib in df["libelle"]],
        text=[f"{fr(p, 1)} %" for p in df["part"]], textposition="outside", cliponaxis=False,
        customdata=df[["n", "prix", "pourboire"]],
        hovertemplate=("<b>%{y}</b><br>%{customdata[0]:,.0f} courses, %{x:.1f} %<br>"
                       "Prix moyen : %{customdata[1]:,.2f} $<br>"
                       "Pourboire moyen : %{customdata[2]:,.2f} $<extra></extra>")))
    # marge à droite : sur téléphone, l'étiquette de la plus longue barre ne doit pas être coupée
    fig.update_layout(bargap=0.4, margin_r=40)
    fig.update_xaxes(showticklabels=False, showline=False, range=[0, df["part"].max() * 1.15])
    fig.update_yaxes(side="left", showgrid=False)
    return fig


def barres_jours(df, nom_mois, nb_jours):
    fig = mise_en_forme(go.Figure(), 300)
    for weekend, nom, couleur in SEMAINE:
        serie = df[df["is_weekend"] == weekend]
        fig.add_trace(go.Bar(
            x=[j.day for j in serie["jour"]], y=serie["n"], name=nom, marker_color=couleur,
            customdata=list(zip(serie["day_name"], serie["prix"])),
            hovertemplate=("<b>%{customdata[0]} %{x} " + nom_mois + "</b><br>%{y:,.0f} courses"
                           "<br>Prix moyen : %{customdata[1]:,.2f} $<extra></extra>")))
    moyenne = df["n"].mean()
    fig.add_hline(y=moyenne, line=dict(color=GRIS, width=1, dash="dot"),
                  annotation=dict(text=f"moyenne : {fr(moyenne)}", font=dict(size=12, color=GRIS)),
                  annotation_position="top left")
    fig.update_layout(bargap=0.25)
    fig.update_xaxes(tickvals=[1, 5, 10, 15, 20, 25, 30], range=[0.4, nb_jours + 0.6])
    return fig


def carte_semaine(df, mesure):
    """Carte de chaleur jour x heure, avec la valeur dans les cases et le créneau extrême encadré."""
    colonne, unite, format_valeur, extreme = MESURES[mesure]
    grille = (df.pivot(index="jour", columns="heure", values=colonne)
              .reindex(index=range(1, 8), columns=range(24)))
    moyenne = df[colonne].mean()

    echelle = dict(thickness=10, outlinewidth=0, len=1, x=1.01, tickformat=",.0f",
                   title=dict(text=unite, side="top", font=dict(size=11)))
    if colonne == "courses":
        # en milliers dans les cases et sur l'échelle, pour que les nombres tiennent
        textes = grille.map(lambda v: "" if v != v else fr(v / 1000, 1))
        graduations = list(range(0, int(grille.max().max()) + 1, 2000))
        echelle.update(tickvals=graduations, ticktext=[fr(g / 1000) for g in graduations],
                       title=dict(text="en milliers", side="top", font=dict(size=11)))
    else:
        textes = grille.map(lambda v: "" if v != v else fr(v))

    heures = [f"{h} h" for h in grille.columns]
    jours = [j.capitalize() for j in JOURS]
    fig = go.Figure(go.Heatmap(
        z=grille.values, x=heures, y=jours, text=textes.values, texttemplate="%{text}",
        textfont=dict(size=10), hoverinfo="skip", xgap=2, ygap=2, colorbar=echelle,
        colorscale=[[0, "#eef2f8"], [0.25, BLEU_CLAIR], [0.6, BLEU], [1, BLEU_FONCE]]))

    # Plotly ne sait pas sélectionner une case de heatmap : on pose un point invisible sur
    # chaque case, c'est lui qui reçoit le clic et affiche l'infobulle.
    cases = grille.stack().reset_index(name="valeur")
    fig.add_trace(go.Scatter(
        x=[f"{h} h" for h in cases["heure"]], y=[jours[j - 1] for j in cases["jour"]], mode="markers",
        marker=dict(symbol="square", size=30, color="rgba(0,0,0,0)"),
        selected=dict(marker=dict(opacity=0)), unselected=dict(marker=dict(opacity=0)),
        customdata=list(zip(cases["valeur"], 100 * (cases["valeur"] / moyenne - 1))),
        hovertemplate=("<b>%{y}, %{x}</b><br>%{customdata[0]:" + format_valeur + "} " + unite
                       + "<br>%{customdata[1]:+.0f} % par rapport à la moyenne"
                       + "<br><i>clic : filtrer cette heure</i><extra></extra>")))
    mise_en_forme(fig, 330, legende=False)
    fig.update_xaxes(showline=False, tickvals=[f"{h} h" for h in range(0, 24, 3)])
    fig.update_yaxes(side="left", showgrid=False, autorange="reversed", tickformat="")

    # créneau le plus chargé (ou le plus lent pour la vitesse), encadré sur la carte
    ligne = df.loc[df[colonne].idxmax() if extreme == "max" else df[colonne].idxmin()]
    j, h = int(ligne["jour"]) - 1, int(ligne["heure"])
    fig.add_shape(type="rect", x0=h - 0.5, x1=h + 0.5, y0=j - 0.5, y1=j + 0.5,
                  line=dict(color=TURQUOISE, width=3))
    return fig, ligne


def barres_prix(df):
    ordre = df.groupby("arrondissement")["prix"].max().sort_values().index.tolist()
    fig = mise_en_forme(go.Figure(), 420)
    for type_zone, couleur in [("Yellow Zone", BLEU_FONCE), ("Boro Zone", BLEU_CLAIR), ("Aéroports", TURQUOISE)]:
        sous = df[df["type_zone"] == type_zone]
        fig.add_trace(go.Bar(
            y=sous["arrondissement"], x=sous["prix"], orientation="h", name=type_zone, marker_color=couleur,
            text=[f"{fr(p, 2)} $" for p in sous["prix"]], textposition="outside", cliponaxis=False,
            customdata=sous[["n", "distance"]],
            hovertemplate=("<b>%{y}, " + type_zone + "</b><br>%{x:,.2f} $ en moyenne<br>"
                           "%{customdata[0]:,.0f} courses de %{customdata[1]:,.1f} miles en moyenne"
                           "<extra></extra>")))
    fig.update_layout(barmode="group", bargap=0.3, bargroupgap=0.08, margin_r=52)
    fig.update_xaxes(showticklabels=False, showline=False, range=[0, df["prix"].max() * 1.12])
    fig.update_yaxes(side="left", showgrid=False, categoryorder="array", categoryarray=ordre)
    return fig


def barres_destinations(df, departs):
    fig = mise_en_forme(go.Figure(), 420, marge_haut=66)
    for destination, couleur in [("Manhattan", BLEU_FONCE), ("Brooklyn", BLEU), ("Queens", TURQUOISE),
                                 ("Bronx", BLEU_CLAIR), ("Autres", GRIS_CLAIR)]:
        sous = df[df["arrivee"] == destination]
        fig.add_trace(go.Bar(
            y=sous["depart"], x=sous["part"], orientation="h", name=destination, marker_color=couleur,
            text=[f"{fr(p)} %" if p >= 10 else "" for p in sous["part"]], textposition="inside",
            insidetextanchor="middle", textangle=0,
            textfont=dict(color=TEXTE if destination in ("Bronx", "Autres") else "white"),
            customdata=sous["n"],
            hovertemplate=("<b>De %{y} vers " + destination + "</b><br>%{x:,.1f} % des départs<br>"
                           "%{customdata:,.0f} courses<extra></extra>")))
    fig.update_layout(barmode="stack", bargap=0.35, uniformtext=dict(minsize=11, mode="hide"))
    fig.update_xaxes(showticklabels=False, showline=False, range=[0, 100])
    fig.update_yaxes(side="left", showgrid=False, categoryorder="array", categoryarray=departs[::-1])
    return fig
