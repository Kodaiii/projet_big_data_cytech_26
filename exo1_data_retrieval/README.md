# Exercice 1 : collecte des données vers le data lake (RustFS)

Télécharge les fichiers parquet mensuels des taxis jaunes de NYC
(https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page) et les dépose dans RustFS.

## Prérequis

- Java 17 : Spark 4.2 ne tourne pas sur Java 11 (`java -version` pour vérifier)
- sbt
- La stack lancée depuis la racine du dépôt : `docker compose up -d`

## Lancer

Depuis `exo1_data_retrieval/` :

| Étape du sujet | Commande | Résultat |
|---|---|---|
| 1. Télécharger dans `data/raw` | `sbt "run local 2026-01"` | `data/raw/yellow_tripdata_2026-01.parquet` |
| 2. Uploader le fichier local dans RustFS | `sbt "run upload 2026-01"` | `s3a://data/nyc_raw/yellow_tripdata_2026-01.parquet` |
| 3. Télécharger directement dans RustFS | `sbt "run direct 2026-01"` | `s3a://data/nyc_raw/yellow_tripdata_2026-01.parquet` |

- Plusieurs mois d'un coup : `sbt "run direct 2025-11 2025-12 2026-01"`
- Après chaque envoi, le fichier est relu depuis RustFS et son nombre de lignes affiché (2026-01 : 3 724 889).
- Le bucket `data` est créé automatiquement s'il n'existe pas.
- Console RustFS : http://localhost:9001 (rustfsadmin / rustfsadmin)

## Convention dans le data lake (pour l'exercice 2)

```
s3a://data/nyc_raw/yellow_tripdata_AAAA-MM.parquet
```

Un fichier par mois, identique au fichier publié par NYC (pas réécrit par Spark).
Pour tout lire d'un coup : `spark.read.parquet("s3a://data/nyc_raw/*.parquet")`.

`nyc_raw` est un dossier du bucket `data` : un nom de bucket S3 ne peut pas contenir de `_`.

## Configuration

Par défaut, les valeurs du `docker-compose.yml`. Pour un autre RustFS (déploiement) :
`S3_ENDPOINT`, `S3_ACCESS_KEY`, `S3_SECRET_KEY`, par exemple
`S3_ENDPOINT=http://rustfs:9000 sbt "run direct 2026-01"`.
