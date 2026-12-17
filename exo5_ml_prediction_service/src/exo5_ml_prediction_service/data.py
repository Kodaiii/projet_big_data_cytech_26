import os

import pandas as pd

data_path = "s3://data/nyc_raw/yellow_tripdata_"


def load_trips(month: str) -> pd.DataFrame:
    """Charge les courses d'un mois depuis RustFS.

    Parameters
    ----------
    month : str
        Mois au format AAAA-MM.

    Returns
    -------
    pd.DataFrame
        Les courses brutes du mois.
    """
    storage_options = {
        "endpoint_url": os.environ.get("S3_ENDPOINT", "http://localhost:9000"),
        "key": os.environ.get("S3_ACCESS_KEY", "rustfsadmin"),
        "secret": os.environ.get("S3_SECRET_KEY", "rustfsadmin"),
    }
    dataframe = pd.read_parquet(
        f"{data_path}{month}.parquet", storage_options=storage_options
    )
    return dataframe


if __name__ == "__main__":
    df = load_trips("2026-01")
    print(df[["fare_amount", "trip_distance", "passenger_count"]].describe())
    print(df[["fare_amount", "trip_distance"]].quantile(0.999))
    print(df["RatecodeID"].value_counts())
    print(df["tpep_pickup_datetime"][0])
