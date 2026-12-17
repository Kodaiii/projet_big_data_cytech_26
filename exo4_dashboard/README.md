# Exercice 4 : tableau de bord

Tableau de bord Streamlit branché sur le data warehouse PostgreSQL de l'exercice 3. Le projet est géré avec uv.

## Lancer

La base doit tourner et contenir des courses dans `fact_trip` :

```bash
docker compose up -d postgres
```

Puis, depuis `exo4_dashboard/` :

```bash
uv sync
uv run streamlit run app.py
```

Le tableau de bord s'ouvre sur http://localhost:8501.

La connexion se règle par variables d'environnement : `POSTGRES_HOST` (localhost par défaut), `POSTGRES_PORT` (5432), `POSTGRES_DB` (nyc_taxi_dw), `POSTGRES_USER` et `POSTGRES_PASSWORD` (postgres). Si la base écoute sur un autre port, par exemple 5433 :

```bash
POSTGRES_PORT=5433 uv run streamlit run app.py
```

## Fichiers

| Fichier | Rôle |
|---|---|
| `app.py` | la page : filtres, mise en page, textes |
| `database.py` | connexion et requêtes SQL |
| `charts.py` | graphiques Plotly |
| `style.py` | couleurs, libellés en français, CSS |
| `.streamlit/config.toml` | thème (couleurs, police Montserrat) |

## Vues

Les filtres de la barre latérale (mois, dates, jours, heures, arrondissement de départ, moyen de paiement) recalculent toutes les vues. Un filtre vide garde toutes les valeurs. Les graphiques des jours, de la semaine type et des prix filtrent aussi la page quand on clique dessus.

| Vue | Tables utilisées |
|---|---|
| Courses par heure, semaine et week-end | `fact_trip`, `dim_date` |
| Moyens de paiement | `fact_trip`, `dim_payment_type` |
| Courses par jour du mois | `fact_trip`, `dim_date` |
| Semaine type (courses, prix ou vitesse par jour et par heure) | `fact_trip`, `dim_date` |
| Prix moyen selon l'arrondissement et le type de zone de départ | `fact_trip`, `dim_zone`, `dim_borough`, `dim_service_zone` |
| Destination selon l'arrondissement de départ | `fact_trip`, `dim_zone` et `dim_borough` deux fois (départ et arrivée) |
| Zones de départ les plus fréquentes | `fact_trip`, `dim_zone`, `dim_borough` |

Les requêtes sont paramétrées (pas de valeurs collées dans le SQL) et gardées en cache par `st.cache_data`, ce qui évite de relire les 3,7 millions de courses quand on revient à un filtre déjà vu.
