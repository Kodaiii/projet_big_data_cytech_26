#!/usr/bin/env bash
# Lance Airflow en local (scheduler + interface) avec la config de l'exercice 6.
# A lancer depuis exo6_orchestration/ : ./lancer_airflow.sh
set -e
cd "$(dirname "$0")"

# Airflow range sa base SQLite et ses logs ici (ignoré par git)
export AIRFLOW_HOME="$PWD/airflow_home"
# Notre DAG, sans les dizaines de DAG d'exemple
export AIRFLOW__CORE__DAGS_FOLDER="$PWD/dags"
export AIRFLOW__CORE__LOAD_EXAMPLES=False

# Le 8080 est déjà pris par le Spark master du docker-compose
export AIRFLOW__API__PORT=8090

# Depuis Airflow 3, un DAG @monthly lancé le 1er février a
# data_interval_start = 1er février, donc il traiterait février (pas encore
# publié). Avec cette option on retrouve le comportement d'Airflow 2 :
# data_interval_start = 1er janvier, donc le run traite le mois qui vient de finir.
export AIRFLOW__SCHEDULER__CREATE_CRON_DATA_INTERVALS=True

uv run airflow standalone
