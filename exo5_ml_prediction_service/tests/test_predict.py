import os

import pytest

from exo5_ml_prediction_service.predict import predict_fares
from exo5_ml_prediction_service.train import MODEL_PATH
from test_features import make_trip


def test_predict_refuses_invalid_trip():
    with pytest.raises(ValueError):
        predict_fares(make_trip(trip_distance=0.0))


# Le modèle doit avoir été entraîné avec train.py
@pytest.mark.skipif(not os.path.exists(MODEL_PATH), reason="lancer train.py")
def test_predict_returns_positive_price():
    prices = predict_fares(make_trip())
    assert len(prices) == 1
    assert prices.iloc[0] > 0
