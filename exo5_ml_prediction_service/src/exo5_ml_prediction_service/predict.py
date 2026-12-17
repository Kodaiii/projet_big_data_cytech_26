import joblib
import pandas as pd

from exo5_ml_prediction_service.features import build_features, validate_inputs
from exo5_ml_prediction_service.train import MODEL_PATH


def predict_fares(trips: pd.DataFrame) -> pd.Series:
    """Prédit le prix (fare_amount) de nouvelles courses.

    Parameters
    ----------
    trips : pd.DataFrame
        Courses avec les colonnes brutes NYC (date de départ, distance,
        passagers, RatecodeID, zones de départ et d'arrivée).

    Returns
    -------
    pd.Series
        Le prix prédit pour chaque course.

    Raises
    ------
    ValueError
        Si une course ne passe pas validate_inputs.
    """
    valid = validate_inputs(trips)
    # À l'inférence, une course invalide est refusée au lieu d'être ignorée
    if len(valid) < len(trips):
        raise ValueError(
            "Course invalide : vérifier trip_distance, RatecodeID "
            "et passenger_count"
        )

    saved = joblib.load(MODEL_PATH)
    features = build_features(valid, saved["zones"])
    predictions = saved["model"].predict(features)
    return pd.Series(predictions, index=valid.index, name="fare_amount")


if __name__ == "__main__":
    trips = pd.DataFrame({
        "tpep_pickup_datetime": pd.to_datetime(
            ["2026-03-02 08:30", "2026-03-06 18:00"]
        ),
        "trip_distance": [2.0, 17.5],
        "passenger_count": [1, 2],
        "RatecodeID": [1, 2],
        # Midtown -> Upper East Side, puis JFK -> Times Square
        "PULocationID": [161, 132],
        "DOLocationID": [237, 230],
    })
    print(predict_fares(trips))
