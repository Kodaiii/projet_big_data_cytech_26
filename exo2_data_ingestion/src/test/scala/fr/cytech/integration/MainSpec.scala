package fr.cytech.integration

import org.apache.spark.sql.SparkSession
import org.scalatest.BeforeAndAfterAll
import org.scalatest.funsuite.AnyFunSuite

class MainSpec extends AnyFunSuite with BeforeAndAfterAll {

  // Spark local, sans connexion à RustFS
  lazy val spark: SparkSession = SparkSession.builder()
    .master("local[1]")
    .appName("MainSpec")
    .getOrCreate()

  import spark.implicits._

  override def afterAll(): Unit = spark.stop()

  // Combien de lignes sont gardées parmi celles fournies ?
  // Option permet de fournir None, c'est-à-dire une valeur absente (null)
  def kept(rows: (Option[Int], Option[Int], Option[String], Option[Int])*): Long = {
    val df = rows.toDF("VendorID", "RatecodeID", "store_and_fwd_flag", "payment_type")
    df.filter(Main.buildRules().map(_._2).reduce(_ && _)).count()
  }

  test("une ligne conforme au dictionnaire est gardée") {
    assert(kept((Some(1), Some(1), Some("N"), Some(1))) == 1)
  }

  test("un VendorID hors dictionnaire est rejeté") {
    assert(kept((Some(3), Some(1), Some("N"), Some(1))) == 0)
  }

  test("RatecodeID 99 (inconnu) est accepté") {
    assert(kept((Some(1), Some(99), Some("N"), Some(1))) == 1)
  }

  test("un RatecodeID hors dictionnaire est rejeté") {
    assert(kept((Some(1), Some(7), Some("N"), Some(1))) == 0)
  }

  test("un store_and_fwd_flag autre que Y ou N est rejeté") {
    assert(kept((Some(1), Some(1), Some("X"), Some(1))) == 0)
  }

  test("un payment_type hors dictionnaire est rejeté") {
    assert(kept((Some(1), Some(1), Some("N"), Some(7))) == 0)
  }

  test("les valeurs absentes sont acceptées") {
    assert(kept((Some(1), None, None, Some(1))) == 1)
  }

  test("seules les lignes invalides sont retirées d'un lot mélangé") {
    val n = kept(
      (Some(1), Some(1), Some("N"), Some(1)), // ok
      (Some(2), Some(99), Some("Y"), Some(0)), // ok
      (Some(9), Some(1), Some("N"), Some(1)) // VendorID invalide
    )
    assert(n == 2)
  }
}