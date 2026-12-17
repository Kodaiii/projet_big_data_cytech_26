package fr.cytech.integration

import org.apache.spark.sql.functions._
import org.apache.spark.sql.{Column, DataFrame, SparkSession}

object Main {

  val endpoint  = sys.env.getOrElse("S3_ENDPOINT", "http://localhost:9000")
  val accessKey = sys.env.getOrElse("S3_ACCESS_KEY", "rustfsadmin")
  val secretKey = sys.env.getOrElse("S3_SECRET_KEY", "rustfsadmin")

  val rawDir   = "s3a://data/nyc_raw"
  val cleanDir = "s3a://data/nyc_clean"

  def main(args: Array[String]): Unit = {
    val month = args(0) // exemple : 2025-01
    val spark = createSpark()
    try {
      val raw = spark.read.parquet(s"$rawDir/yellow_tripdata_$month.parquet")
      raw.cache() // garde le tableau en mémoire pour ne pas le relire à chaque count

      val rules = buildRules()
      val valid = raw.filter(rules.map(_._2).reduce(_ && _))

      val total = raw.count()
      val kept  = valid.count()
      println(s"Lignes brutes  : $total")
      println(s"Lignes valides : $kept")
      println(s"Lignes rejetées: ${total - kept}")

      printRejects(raw, rules)

      // Étape 3 : écriture du résultat propre dans le data lake
      val target = s"$cleanDir/yellow_tripdata_$month.parquet"
      valid.write.mode("overwrite").parquet(target)
      println(s"Écrit dans $target")

      // Vérification : on relit ce qu'on vient d'écrire
      val written = spark.read.parquet(target).count()
      println(s"Relu depuis RustFS : $written lignes")
    } finally spark.stop()
  }

  // Règles tirées du dictionnaire de données TLC (Yellow Taxi Trip Records).
  // Une valeur absente (null) est acceptée : le dictionnaire ne l'interdit pas.
  def buildRules(): Seq[(String, Column)] = Seq(
    "VendorID 1,2,6,7"       -> allowed("VendorID", 1, 2, 6, 7),
    "RatecodeID 1..6 ou 99"  -> allowed("RatecodeID", 1, 2, 3, 4, 5, 6, 99),
    "store_and_fwd_flag Y/N" -> allowed("store_and_fwd_flag", "Y", "N"),
    "payment_type 0..6"      -> allowed("payment_type", 0, 1, 2, 3, 4, 5, 6)
  )

  // Vrai si la colonne vaut une des valeurs permises, ou si elle est vide
  def allowed(column: String, values: Any*): Column =
    coalesce(col(column).isin(values: _*), lit(true))

  // Pour chaque règle, combien de lignes la violent (une ligne peut violer plusieurs règles)
  def printRejects(df: DataFrame, rules: Seq[(String, Column)]): Unit = {
    val counts = rules.map { case (name, rule) =>
      sum(when(!rule, 1).otherwise(0)).alias(name)
    }
    val row = df.agg(counts.head, counts.tail: _*).first()
    println("Rejets par règle :")
    rules.foreach { case (name, _) => println(f"  $name%-25s ${row.getAs[Long](name)}%d") }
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
      .config("spark.hadoop.fs.s3a.fast.upload.buffer", "bytebuffer")
      .getOrCreate()
    spark.sparkContext.setLogLevel("WARN")
    spark
  }
}