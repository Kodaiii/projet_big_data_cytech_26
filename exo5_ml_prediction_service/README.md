Prédiction du prix de la course (prix brut)
Gradient boosting avec une baseline régression linéaire.

On prédit fare_amount, le prix au compteur. Le pourboire et les péages ne sont pas connus avant la course, donc on ne les prend pas.
Le modèle s'entraîne sur janvier 2026 et se teste sur février 2026. Les courses sont lues dans RustFS, dans s3://data/nyc_clean : le parquet validé par la branche 1 de l'exercice 2 (lancer docker compose up -d, puis sbt "run 2026-01 2026-02" dans exo2_data_ingestion avant).

Depuis ce dossier :

```bash
uv run python -m exo5_ml_prediction_service.train
uv run python -m exo5_ml_prediction_service.predict
```

train affiche le RMSE de la baseline (4.74) et du modèle (2.94), puis sauvegarde le modèle dans models/.
predict recharge le modèle et donne le prix de deux courses d'exemple.

Tests et style : uv run pytest et uv run flake8 src tests.
