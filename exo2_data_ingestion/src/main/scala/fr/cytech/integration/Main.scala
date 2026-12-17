package fr.cytech.integration

import java.sql.{Date, DriverManager}
import java.util.Properties

import scala.util.Using

import org.apache.spark.sql.{Column, DataFrame, SparkSession}
import org.apache.spark.sql.functions._

/** Exercice 2 : nettoyage des courses et ingestion multi-branche.
  *
  * Usage (depuis exo2_data_ingestion/) : sbt "run <AAAA-MM> [AAAA-MM ...]"
  *
  * Pour chaque mois, un seul job Spark :
  *   - lit le parquet brut déposé par l'exercice 1 dans s3a://data/nyc_raw
  *   - garde les courses qui respectent le dictionnaire de données de la TLC
  *   - branche 1 : écrit les courses valides en parquet dans s3a://data/nyc_clean (pour le ML)
  *   - branche 2 : les met au format de fact_trip et les insère dans le data warehouse PostgreSQL
  */
object Main {

  // Connexion RustFS
  val endpoint = sys.env.getOrElse("S3_ENDPOINT", "http://localhost:9000")
  val accessKey = sys.env.getOrElse("S3_ACCESS_KEY", "rustfsadmin")
  val secretKey = sys.env.getOrElse("S3_SECRET_KEY", "rustfsadmin")
  val rawDir = "s3a://data/nyc_raw"
  val cleanDir = "s3a://data/nyc_clean"

  // Connexion PostgreSQL (mêmes variables que le tableau de bord de l'exercice 4)
  val postgresHost = sys.env.getOrElse("POSTGRES_HOST", "localhost")
  val postgresPort = sys.env.getOrElse("POSTGRES_PORT", "5432")
  val postgresDb = sys.env.getOrElse("POSTGRES_DB", "nyc_taxi_dw")
  val postgresUser = sys.env.getOrElse("POSTGRES_USER", "postgres")
  val postgresPassword = sys.env.getOrElse("POSTGRES_PASSWORD", "postgres")
  // reWriteBatchedInserts : le driver regroupe les INSERT d'un batch, beaucoup plus rapide
  val jdbcUrl = s"jdbc:postgresql://$postgresHost:$postgresPort/$postgresDb?reWriteBatchedInserts=true"

  val usage = "Usage : sbt \"run <AAAA-MM> [AAAA-MM ...]\""

  // Codes autorisés par le dictionnaire de données des yellow taxis (TLC, mars 2025),
  // les mêmes que les tables de référence de l'exercice 3
  val vendorIds = Seq(1, 2, 6, 7)
  val rateCodeIds = Seq(1, 2, 3, 4, 5, 6, 99)
  val paymentTypes = Seq(0, 1, 2, 3, 4, 5, 6)
  val maxLocationId = 265

  // Montants obligatoires, et ceux qui sont vides pour les courses Flex Fare
  val requiredAmounts = Seq(
    "fare_amount", "extra", "mta_tax", "tip_amount", "tolls_amount",
    "improvement_surcharge", "cbd_congestion_fee", "total_amount"
  )
  val optionalAmounts = Seq("congestion_surcharge", "Airport_fee")

  def fileName(month: String): String = {
    require(month.matches("""\d{4}-(0[1-9]|1[0-2])"""), s"Mois invalide : '$month', format attendu AAAA-MM")
    s"yellow_tripdata_$month.parquet"
  }

  def rawPath(month: String): String = s"$rawDir/${fileName(month)}"

  def cleanPath(month: String): String = s"$cleanDir/${fileName(month)}"

  def main(args: Array[String]): Unit = args.toList match {
    case months if months.nonEmpty =>
      months.foreach(fileName) // valide tous les mois avant de démarrer Spark
      val spark = createSpark()
      try months.foreach(month => runMonth(spark, month))
      finally spark.stop()
    case _ =>
      System.err.println(usage)
      sys.exit(1)
  }

  // Le job d'un mois : une lecture, une validation, puis les deux branches
  def runMonth(spark: SparkSession, month: String): Unit = {
    val raw = spark.read.parquet(rawPath(month))
    val valid = validate(raw).cache()

    val total = raw.count()
    val kept = valid.count()
    println(s"${rawPath(month)} : $total courses, $kept valides, ${total - kept} écartées")
    printRejections(raw)

    // Branche 1 : les courses valides, colonnes d'origine, pour les data scientists
    valid.write.mode("overwrite").parquet(cleanPath(month))
    println(s"Branche 1 : ${cleanPath(month)} écrit")

    // Branche 2 : transformation en mémoire puis ingestion dans fact_trip
    deleteMonth(month)
    toFactTrip(valid, month).write
      .mode("append") // overwrite supprimerait la table et ses contraintes
      .jdbc(jdbcUrl, "fact_trip", jdbcProperties())
    println(s"Branche 2 : $kept courses insérées dans fact_trip")

    valid.unpersist()
  }

  // Une règle par colonne du dictionnaire de données. Une course est valide si elle passe toutes les règles.
  def rules: Seq[(String, Column)] = Seq(
    "VendorID" -> col("VendorID").isin(vendorIds: _*),
    "horaires" -> (col("tpep_pickup_datetime").isNotNull && col("tpep_dropoff_datetime") >= col("tpep_pickup_datetime")),
    "passenger_count" -> (col("passenger_count").isNull || col("passenger_count").between(1, 9)),
    "trip_distance" -> (col("trip_distance") >= 0),
    "RatecodeID" -> (col("RatecodeID").isNull || col("RatecodeID").isin(rateCodeIds: _*)),
    "store_and_fwd_flag" -> (col("store_and_fwd_flag").isNull || col("store_and_fwd_flag").isin("Y", "N")),
    "PULocationID" -> col("PULocationID").between(1, maxLocationId),
    "DOLocationID" -> col("DOLocationID").between(1, maxLocationId),
    "payment_type" -> col("payment_type").isin(paymentTypes: _*),
    "montants" -> (requiredAmounts.map(c => col(c) >= 0) ++ optionalAmounts.map(c => col(c).isNull || col(c) >= 0))
      .reduce(_ && _)
  )

  // Une règle qui vaut NULL (colonne obligatoire vide) compte comme non respectée
  def validate(trips: DataFrame): DataFrame =
    trips.filter(rules.map { case (_, rule) => coalesce(rule, lit(false)) }.reduce(_ && _))

  // Nombre de courses qui ne passent pas chaque règle, en une seule lecture. Une course peut en rater plusieurs.
  def printRejections(trips: DataFrame): Unit = {
    val counts = trips.agg(
      count(lit(1)).as("total"),
      rules.map { case (name, rule) => sum(when(coalesce(rule, lit(false)), 0).otherwise(1)).as(name) }: _*
    ).first()
    rules.foreach { case (name, _) =>
      val rejected = counts.getAs[Long](name)
      if (rejected > 0) println(s"  - $name : $rejected courses refusées")
    }
  }

  // Met les courses valides au format de fact_trip (exercice 3).
  // trip_id, pickup_date et pickup_hour sont calculées par PostgreSQL.
  def toFactTrip(trips: DataFrame, month: String): DataFrame = trips.select(
    lit(Date.valueOf(s"$month-01")).as("source_month"),
    col("VendorID").cast("int").as("vendor_id"),
    col("PULocationID").cast("int").as("pickup_location_id"),
    col("DOLocationID").cast("int").as("dropoff_location_id"),
    // un RatecodeID vide devient 99 (« Null/unknown » dans le dictionnaire)
    coalesce(col("RatecodeID").cast("int"), lit(99)).as("rate_code_id"),
    col("payment_type").cast("int").as("payment_type_id"),
    col("tpep_pickup_datetime").as("pickup_datetime"),
    col("tpep_dropoff_datetime").as("dropoff_datetime"),
    col("passenger_count").cast("int").as("passenger_count"),
    col("trip_distance"),
    // Y / N devient un booléen, vide reste vide
    (col("store_and_fwd_flag") === "Y").as("store_and_fwd_flag"),
    col("fare_amount"),
    col("extra"),
    col("mta_tax"),
    col("tip_amount"),
    col("tolls_amount"),
    col("improvement_surcharge"),
    col("congestion_surcharge"),
    col("Airport_fee").as("airport_fee"),
    col("cbd_congestion_fee"),
    col("total_amount")
  )

  // Supprime les courses déjà chargées pour ce mois : relancer un mois ne crée pas de doublons
  def deleteMonth(month: String): Unit =
    Using.resource(DriverManager.getConnection(jdbcUrl, postgresUser, postgresPassword)) { conn =>
      Using.resource(conn.prepareStatement("DELETE FROM fact_trip WHERE source_month = ?")) { statement =>
        statement.setDate(1, Date.valueOf(s"$month-01"))
        val deleted = statement.executeUpdate()
        if (deleted > 0) println(s"$deleted courses de $month déjà présentes supprimées")
      }
    }

  def jdbcProperties(): Properties = {
    val properties = new Properties()
    properties.setProperty("user", postgresUser)
    properties.setProperty("password", postgresPassword)
    properties.setProperty("driver", "org.postgresql.Driver")
    properties.setProperty("batchsize", "10000")
    properties
  }

  def createSpark(): SparkSession = {
    val spark = SparkSession.builder()
      .appName("exo2_data_ingestion")
      .master("local[*]")
      .config("spark.hadoop.fs.s3a.access.key", accessKey)
      .config("spark.hadoop.fs.s3a.secret.key", secretKey)
      .config("spark.hadoop.fs.s3a.endpoint", endpoint)
      .config("spark.hadoop.fs.s3a.path.style.access", "true")
      .config("spark.hadoop.fs.s3a.connection.ssl.enabled", "false")
      .config("spark.hadoop.fs.s3a.attempts.maximum", "1")
      .config("spark.hadoop.fs.s3a.connection.establish.timeout", "6000")
      .config("spark.hadoop.fs.s3a.connection.timeout", "5000")
      .getOrCreate()
    spark.sparkContext.setLogLevel("WARN")
    spark
  }
}
