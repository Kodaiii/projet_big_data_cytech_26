"""Connexion à PostgreSQL et requêtes sur le data warehouse de l'exercice 3."""
import os

import pandas as pd
import psycopg
import streamlit as st
from psycopg.types.numeric import FloatLoader


@st.cache_resource
def connexion():
    conn = psycopg.connect(
        host=os.getenv("POSTGRES_HOST", "localhost"),
        port=os.getenv("POSTGRES_PORT", "5432"),
        dbname=os.getenv("POSTGRES_DB", "nyc_taxi_dw"),
        user=os.getenv("POSTGRES_USER", "postgres"),
        password=os.getenv("POSTGRES_PASSWORD", "postgres"),
        autocommit=True,
    )
    # NUMERIC -> float, sinon pandas reçoit des Decimal
    conn.adapters.register_loader("numeric", FloatLoader)
    return conn


@st.cache_data(show_spinner="Chargement des données…")
def requete(sql, params=None):
    with connexion().cursor() as cur:
        cur.execute(sql, params)
        colonnes = [c.name for c in cur.description]
        return pd.DataFrame(cur.fetchall(), columns=colonnes)


def courses_filtrees(jointures=""):
    """FROM ... WHERE commun à toutes les requêtes : une course, sa date et sa zone de départ."""
    return f"""
FROM fact_trip f
JOIN dim_date d ON d.date_id = f.pickup_date
JOIN dim_zone zd ON zd.location_id = f.pickup_location_id
JOIN dim_borough bd ON bd.borough_id = zd.borough_id
{jointures}
WHERE f.pickup_date BETWEEN %(debut)s AND %(fin)s
  AND bd.borough_name = ANY(%(arrondissements)s)
  AND f.pickup_hour BETWEEN %(h_min)s AND %(h_max)s
  AND d.day_of_week = ANY(%(jours)s)
  AND f.payment_type_id = ANY(%(paiements)s)
"""


# Vitesse en km/h, calculée sur les courses de durée et de distance plausibles
VITESSE = """
sum(f.trip_distance) FILTER (WHERE duree BETWEEN 60 AND 10800 AND f.trip_distance BETWEEN 0.1 AND 100)
/ nullif(sum(duree) FILTER (WHERE duree BETWEEN 60 AND 10800 AND f.trip_distance BETWEEN 0.1 AND 100), 0)
* 3600 * 1.609
"""
DUREE = "CROSS JOIN LATERAL (SELECT extract(epoch FROM f.dropoff_datetime - f.pickup_datetime) AS duree) t"


def mois_disponibles():
    return requete("SELECT DISTINCT source_month FROM fact_trip ORDER BY 1")["source_month"].tolist()


def arrondissements():
    return requete("SELECT borough_name FROM dim_borough ORDER BY borough_id")["borough_name"].tolist()


def types_paiement():
    df = requete("SELECT payment_type_id, description FROM dim_payment_type ORDER BY payment_type_id")
    return dict(zip(df["payment_type_id"], df["description"]))


def resume(filtres):
    sql = ("SELECT count(*) AS n, avg(f.total_amount) AS prix, avg(f.trip_distance) AS distance, "
           "sum(f.total_amount) AS total" + courses_filtrees())
    return requete(sql, filtres).iloc[0]


def par_heure(filtres):
    sql = ("SELECT d.is_weekend, f.pickup_hour AS heure, "
           "count(*)::float / count(DISTINCT f.pickup_date) AS par_jour"
           + courses_filtrees() + " GROUP BY 1, 2 ORDER BY 1, 2")
    return requete(sql, filtres)


def par_paiement(filtres):
    sql = ("SELECT pt.description, count(*) AS n, avg(f.total_amount) AS prix, avg(f.tip_amount) AS pourboire"
           + courses_filtrees("JOIN dim_payment_type pt ON pt.payment_type_id = f.payment_type_id")
           + " GROUP BY 1 ORDER BY 2")
    return requete(sql, filtres)


def par_jour(filtres):
    sql = ("SELECT f.pickup_date AS jour, d.day_name, d.is_weekend, count(*) AS n, avg(f.total_amount) AS prix"
           + courses_filtrees() + " GROUP BY 1, 2, 3 ORDER BY 1")
    return requete(sql, filtres)


def par_jour_et_heure(filtres):
    sql = (f"SELECT d.day_of_week AS jour, f.pickup_hour AS heure, "
           f"count(*)::float / count(DISTINCT f.pickup_date) AS courses, "
           f"avg(f.total_amount) AS prix, {VITESSE} AS vitesse"
           + courses_filtrees(DUREE) + " GROUP BY 1, 2")
    return requete(sql, filtres)


def par_lieu_depart(filtres):
    sql = ("SELECT bd.borough_name AS arrondissement, sz.service_zone_name AS type_zone, "
           "sum(f.total_amount) AS total, sum(f.trip_distance) AS miles, count(*) AS n"
           + courses_filtrees("JOIN dim_service_zone sz ON sz.service_zone_id = zd.service_zone_id")
           + " GROUP BY 1, 2")
    return requete(sql, filtres)


def par_destination(filtres):
    sql = ("SELECT bd.borough_name AS depart, ba.borough_name AS arrivee, count(*) AS n"
           + courses_filtrees("JOIN dim_zone za ON za.location_id = f.dropoff_location_id\n"
                              "JOIN dim_borough ba ON ba.borough_id = za.borough_id")
           + " GROUP BY 1, 2")
    return requete(sql, filtres)


def zones_principales(filtres, limite=20):
    sql = ("SELECT zd.zone_name AS zone, bd.borough_name AS arrondissement, count(*) AS courses, "
           "avg(f.total_amount) AS prix_moyen, avg(f.trip_distance) AS distance_moyenne"
           + courses_filtrees() + f" GROUP BY 1, 2 ORDER BY 3 DESC LIMIT {int(limite)}")
    return requete(sql, filtres)
