package fr.cytech.integration

import java.net.URI
import java.nio.file.{Files, Paths, StandardCopyOption}

import scala.jdk.CollectionConverters._
import scala.util.Using

import org.apache.hadoop.fs.{FileSystem, Path}
import org.apache.spark.sql.SparkSession
import software.amazon.awssdk.auth.credentials.{AwsBasicCredentials, StaticCredentialsProvider}
import software.amazon.awssdk.regions.Region
import software.amazon.awssdk.services.s3.S3Client
import software.amazon.awssdk.services.s3.model.CreateBucketRequest

/** Exercice 1 : collecte des fichiers parquet des taxis jaunes de NYC vers le data lake RustFS.
  *
  * Usage (depuis exo1_data_retrieval/) : sbt "run <local|upload|direct> <AAAA-MM> [AAAA-MM ...]"
  *   - local  : étape 1, télécharge le fichier dans data/raw
  *   - upload : étape 2, envoie le fichier de data/raw vers RustFS
  *   - direct : étape 3, télécharge directement dans RustFS
  */
object Main {

  val baseUrl = "https://d37ci6vzurychx.cloudfront.net/trip-data"
  val dataDestination = Paths.get("../data/raw")

  // Connexion RustFS
  val endpoint = sys.env.getOrElse("S3_ENDPOINT", "http://localhost:9000")
  val accessKey = sys.env.getOrElse("S3_ACCESS_KEY", "rustfsadmin")
  val secretKey = sys.env.getOrElse("S3_SECRET_KEY", "rustfsadmin")
  val bucket = "data"
  val datalakeDir = s"s3a://$bucket/nyc_raw"

  val usage = "Usage : sbt \"run <local|upload|direct> <AAAA-MM> [AAAA-MM ...]\""

  def fileName(month: String): String = {
    require(month.matches("""\d{4}-(0[1-9]|1[0-2])"""), s"Mois invalide : '$month', format attendu AAAA-MM")
    s"yellow_tripdata_$month.parquet"
  }

  def sourceUrl(month: String): String = s"$baseUrl/${fileName(month)}"

  def lakePath(month: String): String = s"$datalakeDir/${fileName(month)}"

  def main(args: Array[String]): Unit = args.toList match {
    case "local" :: months if months.nonEmpty  => months.foreach(downloadToLocal)
    case "upload" :: months if months.nonEmpty => runOnLake(months, uploadToLake)
    case "direct" :: months if months.nonEmpty => runOnLake(months, downloadToLake)
    case _ =>
      System.err.println(usage)
      sys.exit(1)
  }

  // Étape 1 : télécharge le fichier du mois dans data/raw
  def downloadToLocal(month: String): Unit = {
    val targetFile = dataDestination.resolve(fileName(month))
    // Nom temporaire pour éviter de skip le téléchargement d'un fichier dont le téléchargement a planté
    val tempFile = dataDestination.resolve(s"${fileName(month)}.part")

    // On vérifie si le fichier existe déjà avant de le download
    if (Files.exists(targetFile)) {
      println(s"$targetFile already downloaded !")
    } else {
      Files.createDirectories(dataDestination)
      Using.resource(URI.create(sourceUrl(month)).toURL.openStream()) { in =>
        Files.copy(in, tempFile, StandardCopyOption.REPLACE_EXISTING)
      }
      // Une fois le téléchargement fini on renomme le fichier temporaire
      Files.move(tempFile, targetFile)
      println(s"Downloaded $targetFile")
    }
  }

  // Étape 2 : envoie dans RustFS le fichier déjà présent dans data/raw, à l'identique
  def uploadToLake(spark: SparkSession, month: String): Unit = {
    val targetFile = dataDestination.resolve(fileName(month))
    require(Files.exists(targetFile), s"$targetFile introuvable : lancer d'abord le mode local")
    lakeFileSystem(spark).copyFromLocalFile(false, true, new Path(targetFile.toAbsolutePath.toUri), new Path(lakePath(month)))
  }

  // Étape 3 : copie le flux HTTP directement dans RustFS, sans copie dans data/raw
  def downloadToLake(spark: SparkSession, month: String): Unit = {
    val fs = lakeFileSystem(spark)
    Using.resources(URI.create(sourceUrl(month)).toURL.openStream(), fs.create(new Path(lakePath(month)), true)) {
      (in, out) => in.transferTo(out)
    }
  }

  // Démarre Spark une seule fois, applique l'étape à chaque mois, puis vérifie le résultat
  def runOnLake(months: List[String], step: (SparkSession, String) => Unit): Unit = {
    months.foreach(fileName) // valide tous les mois avant de démarrer Spark
    val spark = createSpark()
    try {
      createBucketIfMissing()
      months.foreach { month =>
        step(spark, month)
        printCount(spark, month)
      }
    } finally spark.stop()
  }

  def createSpark(): SparkSession = {
    val spark = SparkSession.builder()
      .appName("exo1_data_retrieval")
      .master("local[*]")
      .config("spark.hadoop.fs.s3a.access.key", accessKey)
      .config("spark.hadoop.fs.s3a.secret.key", secretKey)
      .config("spark.hadoop.fs.s3a.endpoint", endpoint)
      .config("spark.hadoop.fs.s3a.path.style.access", "true")
      .config("spark.hadoop.fs.s3a.connection.ssl.enabled", "false")
      .config("spark.hadoop.fs.s3a.attempts.maximum", "1")
      .config("spark.hadoop.fs.s3a.connection.establish.timeout", "6000")
      .config("spark.hadoop.fs.s3a.connection.timeout", "5000")
      .config("spark.hadoop.fs.s3a.fast.upload.buffer", "bytebuffer")
      .getOrCreate()
    spark.sparkContext.setLogLevel("WARN")
    spark
  }

  def lakeFileSystem(spark: SparkSession): FileSystem =
    FileSystem.get(new URI(s"s3a://$bucket/"), spark.sparkContext.hadoopConfiguration)

  // S3A ne sait pas créer de bucket donc on le crée avec le SDK AWS s'il n'existe pas encore
  def createBucketIfMissing(): Unit = {
    val client = S3Client.builder()
      .endpointOverride(URI.create(endpoint))
      .region(Region.US_EAST_1) // exigée par le SDK, sans importance pour RustFS
      .forcePathStyle(true)
      .credentialsProvider(StaticCredentialsProvider.create(AwsBasicCredentials.create(accessKey, secretKey)))
      .build()
    Using.resource(client) { s3 =>
      if (!s3.listBuckets().buckets().asScala.exists(_.name == bucket)) {
        s3.createBucket(CreateBucketRequest.builder().bucket(bucket).build())
        println(s"Bucket $bucket créé")
      }
    }
  }

  // Check si le parquet est complet et lisible.
  def printCount(spark: SparkSession, month: String): Unit = {
    val dataframe = spark.read.parquet(lakePath(month))
    println(s"${lakePath(month)} : ${dataframe.count()} lignes")
  }
}
