# Exercice 3 : data warehouse en flocon

On utilise PostgreSQL, lancé par le `docker-compose.yml` (service `postgres`).

| Fichier | Rôle |
|---|---|
| `creation.sql` | crée les tables |
| `insertion.sql` | remplit les tables de référence (zones, vendeurs, tarifs, paiements, calendrier) |

## Lancer

```bash
cp .env.example .env   # depuis la racine, une seule fois
docker compose up -d postgres
```

Le mot de passe n'est pas écrit dans `docker-compose.yml`, il est lu dans le fichier `.env` (ignoré par git). Au premier démarrage, PostgreSQL exécute `creation.sql` puis `insertion.sql`. Pour tout recréer après une modification :

```bash
docker compose rm -sf postgres
docker volume rm projet_big_data_cytech_26_postgres-data
docker compose up -d postgres
```

Connexion : base `nyc_taxi_dw`, utilisateur `postgres`, mot de passe celui du `.env`, port 5432. Si le port 5432 est déjà pris sur votre machine, mettez `POSTGRES_PORT=5433` dans le `.env`.

## Le modèle

```mermaid
erDiagram
    fact_trip }o--|| dim_vendor : vendor_id
    fact_trip }o--|| dim_date : pickup_date
    fact_trip }o--|| dim_rate_code : rate_code_id
    fact_trip }o--|| dim_payment_type : payment_type_id
    fact_trip }o--|| dim_zone : "pickup / dropoff"
    dim_zone }o--|| dim_borough : borough_id
    dim_zone }o--|| dim_service_zone : service_zone_id
```

`fact_trip` contient une ligne par course, avec les montants, la distance et le nombre de passagers. Le choix du flocon est justifié dans le rapport, `docs/rapport.md`.

`pickup_date` et `pickup_hour` sont calculées par PostgreSQL à partir de `pickup_datetime` (colonnes `GENERATED`). Le job Spark n'a pas besoin de les envoyer, et elles ne peuvent pas être fausses.

## Ce que doit faire le job Spark (exercice 2, branche 2)

- remplacer un `RatecodeID` vide par 99 (« Null/unknown »)
- garder les courses Flex Fare (`payment_type` 0) même si `passenger_count` et les surcharges sont vides : c'est 29 % des courses de janvier 2026
- enlever les courses avec un montant négatif ou zéro passager, sinon PostgreSQL refuse l'insertion
- ne pas envoyer `trip_id`, `pickup_date` et `pickup_hour`
- écrire en `mode("append")` (`overwrite` supprime la table et ses contraintes)
- ajouter le driver `"org.postgresql" % "postgresql"` dans `build.sbt`

Pour remettre un mois à jour sans doublons, on supprime d'abord ses lignes : `DELETE FROM fact_trip WHERE source_month = '2026-01-01'`.
