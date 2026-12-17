import os

import joblib
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import root_mean_squared_error

from exo5_ml_prediction_service.data import load_trips
from exo5_ml_prediction_service.features import (
    build_features,
    clean_training,
    frequent_zones,
    validate_inputs,
)

TRAIN_MONTH = "2026-01"
TEST_MONTH = "2026-02"
# Relatif au dossier exo5_ml_prediction_service/, d'où on lance le script
MODEL_PATH = "models/fare_model.joblib"
# La baseline n'utilise que les colonnes numériques
BASELINE_COLUMNS = ["trip_distance", "passenger_count", "hour", "weekday"]


def main() -> None:
    """Entraîne la baseline et le modèle, puis sauvegarde le modèle."""
    train = load_trips(TRAIN_MONTH)
    train = clean_training(train)
    train = validate_inputs(train)

    test = load_trips(TEST_MONTH)
    test = clean_training(test)
    test = validate_inputs(test)

    # Zones calculées uniquement sur l'entraînement
    zones = frequent_zones(train)
    x_train = build_features(train, zones)
    x_test = build_features(test, zones)
    y_train = train["fare_amount"]
    y_test = test["fare_amount"]
    print(f"Entraînement : {len(x_train)} lignes, test : {len(x_test)} lignes")

    baseline = LinearRegression()
    baseline.fit(x_train[BASELINE_COLUMNS], y_train)
    baseline_pred = baseline.predict(x_test[BASELINE_COLUMNS])
    baseline_rmse = root_mean_squared_error(y_test, baseline_pred)
    print(f"RMSE baseline : {baseline_rmse:.2f}")

    model = HistGradientBoostingRegressor(
        categorical_features="from_dtype", random_state=42
    )
    model.fit(x_train, y_train)
    model_pred = model.predict(x_test)
    model_rmse = root_mean_squared_error(y_test, model_pred)
    print(f"RMSE modèle : {model_rmse:.2f}")

    os.makedirs("models", exist_ok=True)
    # Les zones sont sauvegardées avec le modèle pour l'inférence
    joblib.dump({"model": model, "zones": zones}, MODEL_PATH)
    print(f"Modèle sauvegardé dans {MODEL_PATH}")


if __name__ == "__main__":
    main()
