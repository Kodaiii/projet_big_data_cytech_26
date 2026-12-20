"""DAG de l'exercice 6 : on enchaîne chaque mois la collecte, l'ingestion
et le réentraînement du modèle.

Les trois tâches appellent les mêmes commandes que celles qu'on lance à la
main depuis la racine du dépôt (voir le README principal).
"""

from datetime import datetime
from pathlib import Path

from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import DAG

# Le DAG est dans exo6_orchestration/dags/, donc la racine du dépôt est
# deux dossiers au-dessus. Comme ça on n'a pas de chemin en dur et ça marche
# chez tout le monde.
REPO_ROOT = Path(__file__).resolve().parents[2]

# Mois traité au format AAAA-MM, celui qu'attendent les jobs Spark.
# Avec @monthly, data_interval_start est le début du mois qui vient de se
# terminer : le run du 1er février traite janvier.
MOIS = "{{ data_interval_start.strftime('%Y-%m') }}"

with DAG(
    dag_id="nyc_taxi_pipeline",
    description="Collecte, ingestion et réentraînement mensuels (taxis jaunes NYC)",
    schedule="@monthly",
    start_date=datetime(2026, 1, 1),
    # On ne veut pas qu'Airflow rattrape tous les mois depuis start_date au
    # premier lancement, seulement le dernier.
    catchup=False,
    # Le téléchargement depuis le site de la TLC plante parfois, on retente
    # deux fois avant de marquer la tâche en échec.
    default_args={"retries": 2},
    tags=["exo6", "nyc_taxi"],
) as dag:

    # Exercice 1 : téléchargement direct du parquet du mois dans RustFS
    t1 = BashOperator(
        task_id="collecte_rustfs",
        bash_command=f'cd "{REPO_ROOT}/exo1_data_retrieval" && sbt "run direct {MOIS}"',
    )

    # Exercice 2 : validation, puis parquet propre (branche 1) et Postgres (branche 2)
    t2 = BashOperator(
        task_id="ingestion_postgres",
        bash_command=f'cd "{REPO_ROOT}/exo2_data_ingestion" && sbt "run {MOIS}"',
    )

    # Exercice 5 : on réentraîne le modèle une fois les nouvelles données chargées
    t3 = BashOperator(
        task_id="entrainement_modele",
        bash_command=(
            f'cd "{REPO_ROOT}/exo5_ml_prediction_service" '
            "&& uv run python -m exo5_ml_prediction_service.train"
        ),
    )

    # Chaque étape a besoin du résultat de la précédente
    t1 >> t2 >> t3
