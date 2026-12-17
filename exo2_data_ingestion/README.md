# Exercice 2 : nettoyage et ingestion multi-branche

Un seul job Spark lit les parquets bruts de l'exercice 1, garde les courses conformes au dictionnaire de données de la TLC, puis se sépare en deux branches :

```
s3a://data/nyc_raw/yellow_tripdata_AAAA-MM.parquet
 ↓ validation
 ├─→ branche 1 : s3a://data/nyc_clean/yellow_tripdata_AAAA-MM.parquet (pour le ML, exercice 5)
 └─→ branche 2 : transformation en mémoire → table fact_trip de PostgreSQL (exercice 3)
```

## Prérequis

- Java 17 ou plus, sbt
- La stack lancée depuis la racine du dépôt : `docker compose up -d`. Les tables de l'exercice 3 sont créées au premier démarrage de PostgreSQL.
- Les mois à traiter déjà dans RustFS (exercice 1 : `sbt "run direct 2026-01"`)

## Lancer

Depuis `exo2_data_ingestion/` :

| Commande | Résultat |
|---|---|
| `sbt "run 2026-01"` | traite janvier 2026 |
| `sbt "run 2026-01 2026-02"` | traite plusieurs mois d'un coup |
| `sbt test` | lance les tests de `MainSpec` |

Pour chaque mois, le job affiche le nombre de courses lues, gardées et écartées, puis le nombre de courses refusées par chaque règle :

```
s3a://data/nyc_raw/yellow_tripdata_2026-01.parquet : 3724889 courses, 3670075 valides, 54814 écartées
  - horaires : 1 courses refusées
  - passenger_count : 14787 courses refusées
  - montants : 40049 courses refusées
Branche 1 : s3a://data/nyc_clean/yellow_tripdata_2026-01.parquet écrit
Branche 2 : 3670075 courses insérées dans fact_trip
```

Relancer un mois ne crée pas de doublons : la branche 1 écrase le parquet du mois, la branche 2 supprime d'abord les lignes du mois (`source_month`) avant de les réinsérer.

## Règles de validation

Tirées du dictionnaire de données des yellow taxis (TLC, mars 2025), les mêmes codes que les tables de référence de l'exercice 3.

| Colonne | Règle |
|---|---|
| `VendorID` | 1, 2, 6 ou 7 |
| `tpep_pickup_datetime`, `tpep_dropoff_datetime` | renseignées, dépose après la prise en charge |
| `passenger_count` | de 1 à 9, ou vide (courses Flex Fare) |
| `trip_distance` | positive ou nulle |
| `RatecodeID` | 1 à 6 ou 99, ou vide |
| `store_and_fwd_flag` | Y, N ou vide |
| `PULocationID`, `DOLocationID` | de 1 à 265 |
| `payment_type` | de 0 à 6 |
| montants | aucun montant négatif ; `congestion_surcharge` et `Airport_fee` peuvent être vides, pas les autres |

## Transformations de la branche 2

- colonnes renommées selon `fact_trip` (`VendorID` → `vendor_id`, `PULocationID` → `pickup_location_id`…)
- `RatecodeID` vide → 99 (« Null/unknown »)
- `store_and_fwd_flag` Y / N → booléen
- `source_month` ajouté (premier jour du mois traité)
- `trip_id`, `pickup_date` et `pickup_hour` ne sont pas envoyées : PostgreSQL les calcule
- écriture en `mode("append")`, par lots de 10 000 lignes

## Configuration

Par défaut, les valeurs du `docker-compose.yml`. Pour une autre stack :

- RustFS : `S3_ENDPOINT`, `S3_ACCESS_KEY`, `S3_SECRET_KEY`
- PostgreSQL : `POSTGRES_HOST`, `POSTGRES_PORT`, `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` (les mêmes que le tableau de bord de l'exercice 4)

Par exemple, si PostgreSQL écoute sur le port 5433 : `POSTGRES_PORT=5433 sbt "run 2026-01"`.
