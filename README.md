Projet Big Data CY Tech sur les courses des taxis jaunes de New York.

Les fichiers mensuels de la TLC sont déposés dans un data lake RustFS, validés par un job Spark puis chargés dans un data warehouse PostgreSQL en flocon. Un tableau de bord Streamlit lit le data warehouse et un modèle de gradient boosting prédit le prix d'une course.

Il faut Docker, Java 17, sbt et uv. Depuis la racine du dépôt

```bash
cp .env.example .env
docker compose up -d
cd exo1_data_retrieval && sbt "run direct 2026-01 2026-02"
cd ../exo2_data_ingestion && sbt "run 2026-01 2026-02"
cd ../exo5_ml_prediction_service && uv run python -m exo5_ml_prediction_service.train
cd ../exo4_dashboard && uv run streamlit run app.py
```

Les tables de l'exercice 3 sont créées par PostgreSQL au premier démarrage. Pour lancer tout ça chaque mois automatiquement, voir exo6_orchestration (Airflow). Chaque dossier a son propre README avec le détail et le rapport est dans docs/rapport.md.
