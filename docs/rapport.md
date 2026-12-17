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

À compléter.
