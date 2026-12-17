import pandas as pd

# Pour exclure les valeurs aberrantes
MAX_FARE = 136.0  # p99.9 de "fare_amount" sur Janvier 2026
MAX_DISTANCE = 29.4  # p99.9 de "trip_distance" sur Janvier 2026

RATE_CODES = [1, 2, 3, 4, 6]  # 5 et 99 exclus par validate_inputs
MAX_ZONES = 254  # 255 catégories max (HistGradientBoosting), avec "other"


def clean_training(df: pd.DataFrame) -> pd.DataFrame:
    """Retire les courses dont le prix est aberrant (entraînement seulement).

    Parameters
    ----------
    df : pd.DataFrame
        Courses avec la colonne fare_amount.

    Returns
    -------
    pd.DataFrame
        Courses avec 0 < fare_amount <= MAX_FARE.
    """
    df = df[(df["fare_amount"] > 0) & (df["fare_amount"] <= MAX_FARE)]
    return df


def validate_inputs(df: pd.DataFrame) -> pd.DataFrame:
    """Garde les courses réalistes (entraînement et inférence).

    Parameters
    ----------
    df : pd.DataFrame
        Courses brutes.

    Returns
    -------
    pd.DataFrame
        Courses avec une distance valide, un RatecodeID connu
        et un passenger_count renseigné.
    """
    df = df[(df["trip_distance"] > 0) & (df["trip_distance"] <= MAX_DISTANCE)]
    df = df[~df["RatecodeID"].isin([5, 99])]
    df = df[df["passenger_count"].notna()]
    return df


def frequent_zones(df: pd.DataFrame) -> list[str]:
    """Liste les zones les plus fréquentes, départ et arrivée confondus.

    Calculé sur les données d'entraînement, puis sauvegardé avec le modèle.

    Parameters
    ----------
    df : pd.DataFrame
        Courses d'entraînement.

    Returns
    -------
    list[str]
        Les MAX_ZONES zones les plus fréquentes.
    """
    counts = pd.concat([df["PULocationID"], df["DOLocationID"]]).value_counts()
    return counts.index[:MAX_ZONES].astype(str).tolist()


def build_features(df: pd.DataFrame, zones: list[str]) -> pd.DataFrame:
    """Construit les colonnes lues par le modèle.

    Parameters
    ----------
    df : pd.DataFrame
        Courses validées par validate_inputs.
    zones : list[str]
        Zones gardées, les autres deviennent "other".

    Returns
    -------
    pd.DataFrame
        Distance, passagers, RatecodeID, heure, jour de la semaine,
        zone de départ et zone d'arrivée.
    """
    pickup = df["tpep_pickup_datetime"]
    # Catégories fixes : mêmes codes à l'entraînement et à l'inférence
    zone_type = pd.CategoricalDtype(zones + ["other"])
    features = pd.DataFrame({
        "trip_distance": df["trip_distance"],
        "passenger_count": df["passenger_count"],
        "RatecodeID": pd.Categorical(df["RatecodeID"], categories=RATE_CODES),
        "hour": pickup.dt.hour,
        "weekday": pickup.dt.day_of_week,
    })
    for column, name in [("PULocationID", "pickup_zone"),
                         ("DOLocationID", "dropoff_zone")]:
        zone = df[column].astype(str)
        # Zone rare ou inconnue -> "other"
        zone = zone.where(zone.isin(zones), "other")
        features[name] = zone.astype(zone_type)
    return features


if __name__ == "__main__":
    from exo5_ml_prediction_service.data import load_trips

    data = load_trips("2026-01")
    print(f"raw: {len(data)}")
    data = clean_training(data)
    print(f"after clean_training: {len(data)}")
    data = validate_inputs(data)
    print(f"after validate_inputs: {len(data)}")

    zones = frequent_zones(data)
    features = build_features(data, zones)
    print(features.dtypes)
    print(features.head())
    assert features["RatecodeID"].notna().all()
    assert features["pickup_zone"].cat.categories.size <= MAX_ZONES + 1
    print("pickup_zone 'other':", (features["pickup_zone"] == "other").sum())
