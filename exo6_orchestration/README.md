# Exercice 6 : orchestration avec Airflow

Un DAG Airflow (`nyc_taxi_pipeline`) qui lance tous les mois la partie intégration de données du projet, dans l'ordre :

```
collecte_rustfs  →  ingestion_postgres  →  entrainement_modele
(exo1 : sbt "run direct <mois>")  (exo2 : sbt "run <mois>")  (exo5 : train)
```

- `schedule="@monthly"`, `catchup=False` : au premier lancement on ne rattrape pas tous les mois passés, seulement le dernier.
- `retries=2` sur chaque tâche, utile quand le téléchargement depuis le site de la TLC échoue.
- Le mois traité vaut `{{ data_interval_start.strftime('%Y-%m') }}`, le mois qui vient de se terminer (le run du 1er mars traite février).

## Prérequis

Les mêmes que pour lancer le projet à la main : Docker, Java 17, sbt et uv, avec la stack démarrée depuis la racine du dépôt (`docker compose up -d`).

## Lancer

Depuis `exo6_orchestration/` :

```bash
./lancer_airflow.sh
```

L'interface est sur http://localhost:8090 (le 8080 est déjà pris par le Spark master). L'utilisateur est `admin`, le mot de passe est affiché dans le terminal au premier lancement et rangé dans `airflow_home/simple_auth_manager_passwords.json.generated`.

Le DAG est en pause quand il apparaît : il faut l'activer dans l'interface. Pour tester un mois précis sans attendre le 1er du mois, on peut aussi lancer un run à la main :

```bash
AIRFLOW_HOME=$PWD/airflow_home AIRFLOW__CORE__DAGS_FOLDER=$PWD/dags uv run airflow dags test nyc_taxi_pipeline 2026-01-01
```

(ici `data_interval_start` vaut le 1er janvier, donc on traite 2026-01)

## Ce que fait le script de lancement

`lancer_airflow.sh` exporte quelques variables avant `airflow standalone` :

| Variable | Pourquoi |
|---|---|
| `AIRFLOW_HOME=./airflow_home` | base SQLite, logs et config d'Airflow restent dans ce dossier (ignoré par git) |
| `AIRFLOW__CORE__DAGS_FOLDER=./dags` | Airflow charge notre DAG |
| `AIRFLOW__CORE__LOAD_EXAMPLES=False` | pas les DAG d'exemple |
| `AIRFLOW__API__PORT=8090` | évite le conflit avec le Spark master |
| `AIRFLOW__SCHEDULER__CREATE_CRON_DATA_INTERVALS=True` | voir plus bas |

Pour la dernière : depuis Airflow 3, un DAG `@monthly` lancé le 1er février a `data_interval_start` = 1er février, et on essaierait de télécharger le mois en cours, qui n'existe pas encore. Cette option remet le comportement d'Airflow 2, où l'intervalle est le mois qui vient de finir.

## Limites

- La TLC publie les fichiers avec environ deux mois de retard. Le run du 1er mars cherche février, qui n'est en général pas encore en ligne : la tâche 1 échoue après ses deux essais. Le run peut être relancé depuis l'interface quand le fichier sort.
- `train.py` s'entraîne toujours sur janvier 2026 et se teste sur février 2026 (voir l'exercice 5) : la tâche 3 ne dépend pas du mois traité, elle reproduit l'entraînement une fois les données à jour.
- `airflow standalone` est fait pour tourner en local, pas en production.
