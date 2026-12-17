# Mini-rapport : Data Engineering pour l'IA, taxis jaunes de New York

Données : fichiers TLC des courses de taxis jaunes de janvier 2026 (3 724 889 courses) et février 2026 (3 399 866 courses).

## Exercice 1 : collecte des données

Le programme Scala (`exo1_data_retrieval/`) récupère les fichiers parquet mensuels des taxis jaunes publiés par la TLC et les dépose dans le data lake RustFS. Les trois étapes du sujet sont trois modes du même programme :

| Étape du sujet | Commande | Résultat |
|---|---|---|
| 1. Télécharger dans `data/raw` | `sbt "run local 2026-01"` | `data/raw/yellow_tripdata_2026-01.parquet` |
| 2. Envoyer le fichier local dans RustFS | `sbt "run upload 2026-01"` | `s3a://data/nyc_raw/yellow_tripdata_2026-01.parquet` |
| 3. Télécharger directement dans RustFS | `sbt "run direct 2026-01"` | `s3a://data/nyc_raw/yellow_tripdata_2026-01.parquet` |

Plusieurs mois peuvent être passés d'un coup (`sbt "run direct 2026-01 2026-02"`).

En mode `local`, le fichier est d'abord écrit sous un nom temporaire (`.part`) puis renommé une fois complet : un téléchargement interrompu n'est jamais pris pour un fichier valide, et un fichier déjà présent n'est pas retéléchargé.

En mode `direct`, le flux HTTP est copié tel quel dans RustFS via le système de fichiers S3A de Spark, sans passer par le disque local. Le fichier n'est pas relu puis réécrit par Spark : le data lake garde le fichier publié par la TLC, à l'identique.

Le connecteur S3A ne sait pas créer de bucket. Le programme crée donc le bucket `data` avec le SDK AWS s'il n'existe pas. Les fichiers bruts sont rangés dans le dossier `nyc_raw` de ce bucket, car un nom de bucket S3 ne peut pas contenir de `_`.

Après chaque envoi, le fichier est relu depuis RustFS et son nombre de lignes affiché, pour vérifier qu'il est complet et lisible : 3 724 889 courses pour janvier 2026, 3 399 866 pour février 2026.

## Exercice 2 : nettoyage et ingestion

Le job Spark (`exo2_data_ingestion/`, Scala) traite un ou plusieurs mois : `sbt "run 2026-01"`. Comme le demande le sujet, c'est un seul job avec deux branches. Le parquet brut est lu une fois dans `s3a://data/nyc_raw`, validé, gardé en cache, puis écrit à deux endroits.

### Validation

Chaque colonne a une règle tirée du dictionnaire de données de la TLC (mars 2025) : codes vendeur, tarif et paiement connus, zones de 1 à 265, dépose après la prise en charge, de 1 à 9 passagers, aucun montant négatif. Les codes autorisés sont les mêmes que ceux des tables de référence de l'exercice 3. Une règle sur une colonne obligatoire vide compte comme non respectée.

Les courses Flex Fare (`payment_type` 0) n'ont ni `passenger_count`, ni `RatecodeID`, ni `congestion_surcharge`, ni `Airport_fee`. Ces colonnes acceptent donc la valeur vide, sinon 29 % des courses auraient été perdues.

Le job affiche le nombre de courses refusées par chaque règle, calculé en une seule lecture du fichier :

| Mois | Courses lues | Gardées | Écartées | Montant négatif | Passagers (0 ou plus de 9) | Horaires |
|---|---|---|---|---|---|---|
| janvier 2026 | 3 724 889 | 3 670 075 | 54 814 (1,47 %) | 40 049 | 14 787 | 1 |
| février 2026 | 3 399 866 | 3 359 632 | 40 234 (1,18 %) | 27 366 | 12 884 | 2 |

Aucune course n'a été refusée pour un code ou une zone inconnus : le fichier de la TLC respecte son dictionnaire sur ces colonnes. Les rejets viennent des montants négatifs et des courses à 0 passager.

### Branche 1 : parquet pour le machine learning

Les courses valides sont écrites avec leurs colonnes d'origine dans `s3a://data/nyc_clean/yellow_tripdata_AAAA-MM.parquet`. L'équipe ML lit ainsi des données déjà validées, au même format que le fichier de la TLC. Le mode `overwrite` remplace le mois s'il est relancé.

### Branche 2 : ingestion dans le data warehouse

Les courses valides sont mises au format de `fact_trip` en mémoire : colonnes renommées, `RatecodeID` vide remplacé par 99, `store_and_fwd_flag` converti en booléen, ajout de `source_month`. `trip_id`, `pickup_date` et `pickup_hour` ne sont pas envoyées, PostgreSQL les calcule. L'écriture passe par JDBC en `mode("append")`, par lots de 10 000 lignes. Le mode `overwrite` aurait supprimé la table et ses contraintes.

Pour qu'un mois relancé ne soit pas compté deux fois, le job supprime d'abord ses lignes (`DELETE FROM fact_trip WHERE source_month = ...`). Janvier 2026 se charge en une minute environ sur un portable, les deux branches comprises.

### Tests

`MainSpec` (`sbt test`) vérifie les règles sur de petites courses construites à la main : une course conforme et une course Flex Fare sont gardées ; un code inconnu, une zone hors limites, zéro passager, un montant négatif ou une dépose avant la prise en charge sont refusés. Il vérifie aussi que `toFactTrip` donne exactement les colonnes de `fact_trip`.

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

Nous avons choisi un tableau de bord Streamlit (`exo4_dashboard/`, projet uv). Il se connecte directement à la base PostgreSQL de l'exercice 3 avec `psycopg` et dessine les graphiques avec Plotly. La capture ci-dessous porte sur janvier 2026. Pour les tests, ce mois a été chargé dans `fact_trip` avant que la branche 2 de l'exercice 2 soit terminée. Le tableau de bord lit la base et marchera tel quel avec les données de Spark.

![Tableau de bord, janvier 2026](images/dashboard.png)

Le code est découpé en quatre fichiers : `database.py` pour les requêtes SQL, `charts.py` pour les graphiques, `style.py` pour les couleurs et les libellés en français, `app.py` pour la page. Les filtres de la barre latérale (mois, dates, jours, heures, arrondissement de départ, moyen de paiement) relancent toutes les requêtes. Les valeurs sont passées en paramètres SQL et les résultats gardés en cache par `st.cache_data`.

Les graphiques servent aussi de filtres : un clic sur une barre de la vue par jour garde ce jour, un clic sur une case de la semaine type garde cette heure, un clic sur une barre de prix garde l'arrondissement. Le survol donne le chiffre exact, et pour la semaine type l'écart à la moyenne. Sur un écran étroit, les blocs passent l'un sous l'autre et la semaine type défile à l'horizontale.

Les vues reposent sur les jointures du flocon :

- l'heure et le jour viennent de `pickup_hour` et de `dim_date`. En semaine, le pic tombe à 18 h avec 8 896 courses par jour en moyenne. À minuit, le week-end compte 6 324 courses par jour, contre 2 425 en semaine ;
- la semaine type croise le jour de `dim_date` et l'heure de prise en charge. On peut y lire le nombre de courses, le prix moyen ou la vitesse moyenne. Le créneau le plus chargé est le mercredi à 18 h, avec environ 9 600 courses par jour ; le plus lent est le mercredi à 11 h, à 14,7 km/h en moyenne ;
- les moyens de paiement viennent de `dim_payment_type`. Les courses Flex Fare pèsent 29,6 % du mois, ce qui justifie les colonnes nullables de la table de faits ;
- le prix moyen par lieu de départ remonte de `dim_zone` vers `dim_borough` et `dim_service_zone`. Les départs des aéroports JFK et LaGuardia font 68 % des courses parties du Queens, et coûtent 79,07 $ et 69,32 $ en moyenne, contre 25,66 $ dans la Yellow Zone de Manhattan ;
- la destination selon l'arrondissement de départ utilise `dim_zone` deux fois. Parmi les courses parties de Manhattan, 93 % y finissent, contre 51 % pour celles parties de Brooklyn.

Le tableau de bord compte 3 670 069 courses et non 3 670 075 : les 6 courses du fichier prises en charge le 31 décembre 2025 ou le 1er février 2026 sortent du filtre sur le mois.

## Exercice 5 : modèle de machine learning

Le modèle prédit le prix d'une course avant le départ. Il est écrit en Python dans `exo5_ml_prediction_service/` (projet uv) et découpé en quatre fichiers : `data.py` lit les courses dans RustFS avec pandas et s3fs, `features.py` nettoie et construit les variables, `train.py` entraîne et évalue, `predict.py` prédit de nouvelles courses.

### La cible

Nous prédisons `fare_amount`, le prix au compteur, et non `total_amount`. Le total ajoute le pourboire, qui dépend du client et n'est enregistré que pour les paiements par carte, et les péages, qui dépendent de l'itinéraire réellement pris. Aucun des deux n'est connu au moment de la prise en charge : ils ajouteraient du bruit sans rapport avec la course.

### Les données et le nettoyage

Le modèle lit le parquet validé par la branche 1 de l'exercice 2 (`s3a://data/nyc_clean`). Il s'entraîne sur janvier 2026 et se teste sur février 2026. Couper par mois plutôt qu'au hasard est plus proche de l'usage réel : prédire le futur à partir du passé.

L'exercice 2 garde les courses conformes au dictionnaire de la TLC. Le modèle ajoute ses propres règles, propres au machine learning, séparées en deux fonctions :

- `clean_training` ne sert qu'à l'entraînement : elle garde les prix strictement positifs et inférieurs à 136 $. À l'inférence, le prix n'existe pas encore.
- `validate_inputs` sert à l'entraînement et à l'inférence : distance entre 0 et 29,4 miles, `RatecodeID` différent de 5 (tarif négocié) et de 99 (inconnu), `passenger_count` renseigné.

Les deux bornes sont le 99,9e centile de janvier, figées dans le code. Le 99e centile (19,8 miles et 71,6 $) écartait 56 % des courses vers Newark et 67 % des courses vers Nassau et Westchester, qui sont longues mais réelles. La condition sur `passenger_count` écarte les 1 087 979 courses Flex Fare de janvier (`payment_type` 0) : leur prix est fixé à l'avance dans l'application, comme un tarif négocié, il n'y a donc rien à prédire. Le data warehouse les garde, car elles comptent pour l'analyse, mais pas pour ce modèle.

Il reste 2 418 716 courses pour l'entraînement et 2 190 555 pour le test.

### Les variables

Nous n'avons gardé que des informations connues quand le passager monte : la distance (estimée par l'application avant le départ), le nombre de passagers, le `RatecodeID`, l'heure et le jour de la semaine de la prise en charge, la zone de départ et la zone d'arrivée (donnée par le passager). L'heure de dépose, le pourboire, les péages, les suppléments, le moyen de paiement et le total sont écartés : les utiliser serait une fuite de données.

Les zones et le `RatecodeID` sont des catégories, pas des nombres : la zone 132 n'est pas « plus grande » que la zone 4. Le modèle accepte au plus 255 catégories par colonne, alors que les courses de janvier passent par 262 zones. Nous gardons les 254 zones les plus fréquentes et regroupons les autres sous `other`, ce qui concerne 6 départs et 26 arrivées. La liste est calculée sur l'entraînement et sauvegardée avec le modèle, pour que l'inférence utilise exactement les mêmes catégories.

### Résultats

| Modèle | RMSE sur février 2026 |
|---|---|
| Régression linéaire (distance, passagers, heure, jour) | 4,74 $ |
| `HistGradientBoostingRegressor` (toutes les variables) | 2,94 $ |

Le modèle est sous l'objectif de 10 de RMSE et fait 38 % d'erreur en moins que la régression linéaire, qui sert de point de comparaison. Le gradient boosting est le choix courant pour des données tabulaires ; celui de scikit-learn gère les catégories directement, sans ajouter de dépendance comme XGBoost.

`predict.py` recharge le modèle et refuse une course qui ne passe pas `validate_inputs`, au lieu de l'ignorer. Sur une course de JFK vers Times Square au tarif aéroport, il prédit 70,44 $, pour un tarif fixe réel de 70 $ : le modèle a appris le forfait à partir du `RatecodeID`.

### Qualité du code

Les fonctions sont documentées au format NumpyDoc avec `pyment`, le code passe `flake8`, et 15 tests `pytest` vérifient les données d'entrée à l'entraînement (`clean_training`, `validate_inputs`) et à l'inférence (`validate_inputs`, `build_features`, refus d'une course invalide par `predict_fares`).

### Limites

Les courses de plus de 136 $ et les courses Flex Fare sont hors du périmètre du modèle, entraînement comme évaluation. Le modèle n'est entraîné que sur un mois : il ne voit ni l'effet des saisons ni celui des changements de tarif de la TLC.
