package fr.cytech.integration

import java.sql.{Date, Timestamp}

import scala.jdk.CollectionConverters._

import org.apache.spark.sql.{DataFrame, Row, SparkSession}
import org.apache.spark.sql.types._
import org.scalatest.BeforeAndAfterAll
import org.scalatest.funsuite.AnyFunSuite

class MainSpec extends AnyFunSuite with BeforeAndAfterAll {

  lazy val spark: SparkSession = {
    val session = SparkSession.builder()
      .appName("MainSpec")
      .master("local[1]")
      .getOrCreate()
    session.sparkContext.setLogLevel("WARN")
    session
  }

  override def afterAll(): Unit = spark.stop()

  // Les colonnes du parquet de la TLC, avec leurs types
  val schema = StructType(Seq(
    StructField("VendorID", IntegerType),
    StructField("tpep_pickup_datetime", TimestampType),
    StructField("tpep_dropoff_datetime", TimestampType),
    StructField("passenger_count", LongType),
    StructField("trip_distance", DoubleType),
    StructField("RatecodeID", LongType),
    StructField("store_and_fwd_flag", StringType),
    StructField("PULocationID", IntegerType),
    StructField("DOLocationID", IntegerType),
    StructField("payment_type", LongType),
    StructField("fare_amount", DoubleType),
    StructField("extra", DoubleType),
    StructField("mta_tax", DoubleType),
    StructField("tip_amount", DoubleType),
    StructField("tolls_amount", DoubleType),
    StructField("improvement_surcharge", DoubleType),
    StructField("total_amount", DoubleType),
    StructField("congestion_surcharge", DoubleType),
    StructField("Airport_fee", DoubleType),
    StructField("cbd_congestion_fee", DoubleType)
  ))

  // Une course valide : Midtown -> Upper East Side, payée par carte
  val validTrip: Map[String, Any] = Map(
    "VendorID" -> 2,
    "tpep_pickup_datetime" -> Timestamp.valueOf("2026-01-05 08:30:00"),
    "tpep_dropoff_datetime" -> Timestamp.valueOf("2026-01-05 08:45:00"),
    "passenger_count" -> 1L,
    "trip_distance" -> 2.1,
    "RatecodeID" -> 1L,
    "store_and_fwd_flag" -> "N",
    "PULocationID" -> 161,
    "DOLocationID" -> 237,
    "payment_type" -> 1L,
    "fare_amount" -> 14.2,
    "extra" -> 0.0,
    "mta_tax" -> 0.5,
    "tip_amount" -> 3.0,
    "tolls_amount" -> 0.0,
    "improvement_surcharge" -> 1.0,
    "total_amount" -> 22.95,
    "congestion_surcharge" -> 2.5,
    "Airport_fee" -> 0.0,
    "cbd_congestion_fee" -> 0.75
  )

  // Construit un DataFrame de courses, chacune étant la course valide avec quelques colonnes changées
  def trips(changes: Map[String, Any]*): DataFrame = {
    val rows = changes.map { change =>
      val trip = validTrip ++ change
      Row.fromSeq(schema.fieldNames.toSeq.map(trip))
    }
    spark.createDataFrame(rows.asJava, schema)
  }

  def validCount(changes: (String, Any)*): Long = Main.validate(trips(changes.toMap)).count()

  test("une course conforme au dictionnaire est gardée") {
    assert(validCount() == 1)
  }

  test("une course Flex Fare sans passagers ni surcharges est gardée") {
    assert(validCount(
      "payment_type" -> 0L, "passenger_count" -> null, "RatecodeID" -> null,
      "store_and_fwd_flag" -> null, "congestion_surcharge" -> null, "Airport_fee" -> null
    ) == 1)
  }

  test("un code inconnu est refusé") {
    assert(validCount("VendorID" -> 3) == 0)
    assert(validCount("RatecodeID" -> 7L) == 0)
    assert(validCount("payment_type" -> 9L) == 0)
    assert(validCount("store_and_fwd_flag" -> "X") == 0)
  }

  test("une zone hors de 1 à 265 est refusée") {
    assert(validCount("PULocationID" -> 0) == 0)
    assert(validCount("DOLocationID" -> 300) == 0)
  }

  test("zéro passager ou plus de 9 est refusé") {
    assert(validCount("passenger_count" -> 0L) == 0)
    assert(validCount("passenger_count" -> 10L) == 0)
  }

  test("un montant négatif ou un montant obligatoire vide est refusé") {
    assert(validCount("fare_amount" -> -5.0) == 0)
    assert(validCount("total_amount" -> -1.0) == 0)
    assert(validCount("congestion_surcharge" -> -2.5) == 0)
    assert(validCount("tip_amount" -> null) == 0)
  }

  test("une dépose avant la prise en charge est refusée") {
    assert(validCount("tpep_dropoff_datetime" -> Timestamp.valueOf("2026-01-05 08:00:00")) == 0)
    assert(validCount("tpep_pickup_datetime" -> null) == 0)
  }

  test("RatecodeID 99 (inconnu) est accepté") {
    assert(validCount("RatecodeID" -> 99L) == 1)
  }

  test("seules les courses invalides sont retirées d'un lot mélangé") {
    val batch = trips(Map(), Map("RatecodeID" -> 99L), Map("VendorID" -> 9))
    assert(Main.validate(batch).count() == 2)
  }

  test("toFactTrip donne les colonnes de fact_trip, sans celles calculées par PostgreSQL") {
    val fact = Main.toFactTrip(trips(Map()), "2026-01")
    assert(!fact.columns.contains("trip_id"))
    assert(!fact.columns.contains("pickup_date"))
    assert(!fact.columns.contains("pickup_hour"))
    assert(fact.columns.toSet == Set(
      "source_month", "vendor_id", "pickup_location_id", "dropoff_location_id", "rate_code_id",
      "payment_type_id", "pickup_datetime", "dropoff_datetime", "passenger_count", "trip_distance",
      "store_and_fwd_flag", "fare_amount", "extra", "mta_tax", "tip_amount", "tolls_amount",
      "improvement_surcharge", "congestion_surcharge", "airport_fee", "cbd_congestion_fee", "total_amount"
    ))
  }

  test("toFactTrip remplace un RatecodeID vide par 99 et convertit store_and_fwd_flag") {
    val fact = Main.toFactTrip(
      trips(Map("RatecodeID" -> null, "store_and_fwd_flag" -> "Y"), Map("store_and_fwd_flag" -> null)),
      "2026-01"
    ).collect()
    assert(fact(0).getAs[Int]("rate_code_id") == 99)
    assert(fact(0).getAs[Boolean]("store_and_fwd_flag"))
    assert(fact(1).getAs[Int]("rate_code_id") == 1)
    assert(fact(1).isNullAt(fact(1).fieldIndex("store_and_fwd_flag")))
    assert(fact(0).getAs[Date]("source_month") == Date.valueOf("2026-01-01"))
  }

  test("un mois mal écrit est refusé") {
    assertThrows[IllegalArgumentException](Main.fileName("2026-13"))
    assert(Main.cleanPath("2026-01") == "s3a://data/nyc_clean/yellow_tripdata_2026-01.parquet")
  }
}
