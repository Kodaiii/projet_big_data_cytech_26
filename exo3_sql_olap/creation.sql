-- Exercice 3 : création du data warehouse (modèle en flocon)
-- Table de faits : fact_trip
-- Dimensions : dim_date, dim_vendor, dim_rate_code, dim_payment_type, dim_zone
-- dim_zone est reliée à dim_borough et dim_service_zone, d'où le flocon.

DROP TABLE IF EXISTS fact_trip;
DROP TABLE IF EXISTS dim_zone;
DROP TABLE IF EXISTS dim_borough;
DROP TABLE IF EXISTS dim_service_zone;
DROP TABLE IF EXISTS dim_vendor;
DROP TABLE IF EXISTS dim_rate_code;
DROP TABLE IF EXISTS dim_payment_type;
DROP TABLE IF EXISTS dim_date;


-- Zones de taxi (fichier taxi_zone_lookup.csv de la TLC)

CREATE TABLE dim_borough (
    borough_id   INT PRIMARY KEY,
    borough_name VARCHAR(30) NOT NULL
);

CREATE TABLE dim_service_zone (
    service_zone_id   INT PRIMARY KEY,
    service_zone_name VARCHAR(30) NOT NULL
);

CREATE TABLE dim_zone (
    location_id     INT PRIMARY KEY,
    zone_name       VARCHAR(100) NOT NULL,
    borough_id      INT NOT NULL REFERENCES dim_borough (borough_id),
    service_zone_id INT NOT NULL REFERENCES dim_service_zone (service_zone_id)
);


-- Codes du dictionnaire de données des yellow taxis

CREATE TABLE dim_vendor (
    vendor_id   INT PRIMARY KEY,
    vendor_name VARCHAR(60) NOT NULL
);

CREATE TABLE dim_rate_code (
    rate_code_id INT PRIMARY KEY,
    description  VARCHAR(40) NOT NULL
);

CREATE TABLE dim_payment_type (
    payment_type_id INT PRIMARY KEY,
    description     VARCHAR(30) NOT NULL
);


-- Calendrier

CREATE TABLE dim_date (
    date_id     DATE PRIMARY KEY,
    year        INT NOT NULL,
    month       INT NOT NULL,
    month_name  VARCHAR(10) NOT NULL,
    day         INT NOT NULL,
    day_of_week INT NOT NULL,  -- 1 = lundi, 7 = dimanche
    day_name    VARCHAR(10) NOT NULL,
    is_weekend  BOOLEAN NOT NULL
);


-- Une ligne par course

CREATE TABLE fact_trip (
    trip_id             BIGSERIAL PRIMARY KEY,
    source_month        DATE NOT NULL,  -- mois du fichier parquet, pour pouvoir recharger un mois

    vendor_id           INT NOT NULL REFERENCES dim_vendor (vendor_id),
    pickup_location_id  INT NOT NULL REFERENCES dim_zone (location_id),
    dropoff_location_id INT NOT NULL REFERENCES dim_zone (location_id),
    rate_code_id        INT NOT NULL REFERENCES dim_rate_code (rate_code_id),
    payment_type_id     INT NOT NULL REFERENCES dim_payment_type (payment_type_id),

    pickup_datetime     TIMESTAMP NOT NULL,
    dropoff_datetime    TIMESTAMP NOT NULL,

    -- calculées par PostgreSQL à partir de pickup_datetime
    pickup_date         DATE GENERATED ALWAYS AS (pickup_datetime::date) STORED REFERENCES dim_date (date_id),
    pickup_hour         INT GENERATED ALWAYS AS (EXTRACT(HOUR FROM pickup_datetime)) STORED,

    passenger_count     INT CHECK (passenger_count BETWEEN 1 AND 9),  -- NULL pour les courses Flex Fare
    trip_distance       NUMERIC(9, 2) NOT NULL CHECK (trip_distance >= 0),
    store_and_fwd_flag  BOOLEAN,

    fare_amount           NUMERIC(9, 2) NOT NULL CHECK (fare_amount >= 0),
    extra                 NUMERIC(9, 2) NOT NULL CHECK (extra >= 0),
    mta_tax               NUMERIC(9, 2) NOT NULL CHECK (mta_tax >= 0),
    tip_amount            NUMERIC(9, 2) NOT NULL CHECK (tip_amount >= 0),
    tolls_amount          NUMERIC(9, 2) NOT NULL CHECK (tolls_amount >= 0),
    improvement_surcharge NUMERIC(9, 2) NOT NULL CHECK (improvement_surcharge >= 0),
    congestion_surcharge  NUMERIC(9, 2) CHECK (congestion_surcharge >= 0),
    airport_fee           NUMERIC(9, 2) CHECK (airport_fee >= 0),
    cbd_congestion_fee    NUMERIC(9, 2) NOT NULL CHECK (cbd_congestion_fee >= 0),
    total_amount          NUMERIC(9, 2) NOT NULL CHECK (total_amount >= 0),

    CHECK (dropoff_datetime >= pickup_datetime)
);

CREATE INDEX idx_trip_pickup_date ON fact_trip (pickup_date);
CREATE INDEX idx_trip_pickup_location ON fact_trip (pickup_location_id);
CREATE INDEX idx_trip_source_month ON fact_trip (source_month);
