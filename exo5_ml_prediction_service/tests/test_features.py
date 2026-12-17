import pandas as pd
import pytest

from exo5_ml_prediction_service.features import (
    MAX_DISTANCE,
    MAX_FARE,
    build_features,
    clean_training,
    validate_inputs,
)

ZONES = ["161", "237"]


def make_trip(**changes) -> pd.DataFrame:
    """Crée une course valide, en remplaçant les colonnes données."""
    trip = {
        "tpep_pickup_datetime": pd.Timestamp("2026-03-02 08:30"),  # lundi
        "trip_distance": 2.0,
        "passenger_count": 1.0,
        "RatecodeID": 1.0,
        "PULocationID": 161,
        "DOLocationID": 237,
        "fare_amount": 12.0,
    }
    trip.update(changes)
    return pd.DataFrame([trip])


@pytest.mark.parametrize("fare", [-5.0, 0.0, MAX_FARE + 1])
def test_clean_training_removes_bad_fare(fare):
    assert clean_training(make_trip(fare_amount=fare)).empty


def test_clean_training_keeps_normal_fare():
    assert len(clean_training(make_trip())) == 1


@pytest.mark.parametrize("changes", [
    {"trip_distance": 0.0},
    {"trip_distance": MAX_DISTANCE + 1},
    {"RatecodeID": 5.0},
    {"RatecodeID": 99.0},
    {"passenger_count": None},
])
def test_validate_inputs_removes_invalid_trip(changes):
    assert validate_inputs(make_trip(**changes)).empty


def test_validate_inputs_keeps_valid_trip():
    assert len(validate_inputs(make_trip())) == 1


def test_build_features_columns():
    features = build_features(make_trip(), ZONES)
    assert list(features.columns) == [
        "trip_distance",
        "passenger_count",
        "RatecodeID",
        "hour",
        "weekday",
        "pickup_zone",
        "dropoff_zone",
    ]


def test_build_features_hour_and_weekday():
    features = build_features(make_trip(), ZONES)
    assert features["hour"].iloc[0] == 8
    assert features["weekday"].iloc[0] == 0


def test_build_features_unknown_zone_becomes_other():
    features = build_features(make_trip(PULocationID=999), ZONES)
    assert features["pickup_zone"].iloc[0] == "other"
