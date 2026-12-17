Prédiction du prix de la course (prix brut)
Gradient boosting avec une baseline régression linéaire.

On prédit fare_amount, le prix au compteur. Le pourboire et les péages ne sont pas connus avant la course, donc on ne les prend pas.
Le modèle s'entraîne sur janvier 2026 et se teste sur février 2026, lus depuis RustFS (lancer docker compose up -d avant).

Depuis ce dossier :

```bash
uv run python -m exo5_ml_prediction_service.train
uv run python -m exo5_ml_prediction_service.predict
```

train affiche le RMSE de la baseline (4.74) et du modèle (2.94), puis sauvegarde le modèle dans models/.
predict recharge le modèle et donne le prix de deux courses d'exemple.

Tests et style : uv run pytest et uv run flake8 src tests.
