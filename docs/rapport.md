# Mini-rapport : Data Engineering pour l'IA, taxis jaunes de New York

Données : fichier TLC des courses de taxis jaunes de janvier 2026, 3 724 889 courses.

## Exercice 1 : collecte des données

À compléter.

## Exercice 2 : nettoyage et ingestion

À compléter.

## Exercice 3 : data warehouse en flocon

Le data warehouse tourne sous PostgreSQL 17, ajouté comme service `postgres` dans `docker-compose.yml`. Au premier démarrage, PostgreSQL exécute `exo3_sql_olap/creation.sql` (tables et contraintes) puis `exo3_sql_olap/insertion.sql` (données de référence).

### Le modèle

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

La table de faits `fact_trip` garde une ligne par course : horaires, distance, nombre de passagers et les dix colonnes de montants. Elle pointe vers cinq dimensions. `dim_zone` est utilisée deux fois, pour la zone de prise en charge et pour la zone de dépose.

### Pourquoi un flocon

Le fichier `taxi_zone_lookup.csv` de la TLC donne déjà une hiérarchie : les 265 zones se rangent dans 8 arrondissements (Manhattan, Queens, Brooklyn…) et dans 5 types de zone (Yellow Zone, Boro Zone, Airports…). Nous avons placé ces deux niveaux dans leurs propres tables, `dim_borough` et `dim_service_zone`, au lieu de répéter le nom de l'arrondissement sur les 265 lignes de `dim_zone`. Un nom d'arrondissement n'existe donc qu'une fois, et une requête « par arrondissement » ou « par type de zone » remonte la hiérarchie par une jointure.

Une étoile aurait mis l'arrondissement et le type de zone en colonnes de `dim_zone`. C'est une jointure de moins, mais la hiérarchie n'apparaît plus dans le schéma et les libellés sont recopiés. Le coût du flocon reste faible ici : les deux sous-dimensions comptent 8 et 5 lignes. Une constellation n'avait pas de sens, car le sujet ne porte que sur un seul processus métier, la course, donc une seule table de faits.

Les autres dimensions (vendeur, tarif, moyen de paiement) sont de simples listes de codes tirées du dictionnaire de données de la TLC (mars 2025). Elles n'ont pas de niveau supérieur et restent d'un seul tenant. `dim_date` est remplie par `generate_series` du 1er janvier 2009 au 31 décembre 2030 (8 035 jours), avec le nom du jour et du mois en français et un indicateur de week-end.

### Contraintes

- Clés étrangères de la table de faits vers les dimensions : une course qui cite le vendeur 3 ou la zone 300 est refusée.
- `CHECK` sur les montants (pas de montant négatif), sur `passenger_count` (de 1 à 9) et sur l'ordre des horaires (dépose après prise en charge).
- `pickup_date` et `pickup_hour` sont des colonnes `GENERATED` calculées par PostgreSQL à partir de `pickup_datetime`. Le job Spark n'a pas à les envoyer et elles ne peuvent pas contredire l'horaire.
- `passenger_count`, `store_and_fwd_flag`, `congestion_surcharge` et `airport_fee` acceptent la valeur vide. Le fichier de janvier 2026 compte 1 088 058 courses Flex Fare (`payment_type` 0) sans ces informations. Une contrainte `NOT NULL` aurait écarté 29 % des courses.
- `rate_code_id` est obligatoire. Le job Spark remplace un `RatecodeID` vide par 99 (« Null/unknown »), code prévu par le dictionnaire.

Avec ces règles, 3 670 075 courses de janvier 2026 entrent dans la table et 54 814 (1,47 %) sont écartées, surtout pour un montant négatif ou un nombre de passagers à 0.

## Exercice 4 : tableau de bord

À compléter.

## Exercice 5 : modèle de machine learning

À compléter.
