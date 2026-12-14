package fr.cytech.integration
import java.nio.file.{Files, Paths, StandardCopyOption}
import java.net.URI
import scala.util.Using
import org.apache.spark.sql.SparkSession
import org.apache.hadoop.fs.{FileSystem, Path}

object Main {
  def main(args: Array[String]): Unit = {

    val month = "2026-01"
    val fileName = s"yellow_tripdata_$month.parquet" 
    val link = s"https://d37ci6vzurychx.cloudfront.net/trip-data/$fileName"
    val dataDestination = Paths.get("../data/raw")

    // Nom temporaire pour éviter de skip le téléchargement d'un fichier dont le téléchargement a planté
    val tempFile = dataDestination.resolve(s"$fileName.part")
    val targetFile = dataDestination.resolve(fileName)

    // On vérifie si le fichier existe déjà avant de le download
    if (Files.exists(targetFile)) {
      println("File already downloaded !")  
    } else {
      Using.resource(URI.create(link).toURL.openStream()) { in =>
        Files.copy(in, tempFile, StandardCopyOption.REPLACE_EXISTING)
      }
      // Une fois le téléchargement fini on renomme le fichier temporaire
      Files.move(tempFile, targetFile)
    }

    val spark = SparkSession.builder()
      .appName("exo1_data_retrieval")
      .master("local[*]")
      .config("spark.hadoop.fs.s3a.access.key", "rustfsadmin")
      .config("spark.hadoop.fs.s3a.secret.key", "rustfsadmin")
      .config("spark.hadoop.fs.s3a.endpoint", "http://localhost:9000/") // A changer lors du déploiement
      .config("spark.hadoop.fs.s3a.path.style.access", "true")
      .config("spark.hadoop.fs.s3a.connection.ssl.enabled", "false")
      .config("spark.hadoop.fs.s3a.attempts.maximum", "1")
      .config("spark.hadoop.fs.s3a.connection.establish.timeout", "6000")
      .config("spark.hadoop.fs.s3a.connection.timeout", "5000")
      .getOrCreate()
    spark.sparkContext.setLogLevel("WARN")
    // val targetFilePath = targetFile.toString
    // val dataframe = spark.read.parquet(targetFilePath)
    val datalakePath = s"s3a://data/nyc_raw/$fileName"

    // dataframe.write.mode("overwrite").parquet(s"s3a://data/nyc_raw/$fileName")

    val fs = FileSystem.get(new URI("s3a://data/"), spark.sparkContext.hadoopConfiguration)

    Using.resources(URI.create(link).toURL.openStream(), fs.create(new Path(datalakePath), true)) {(in, out) =>
      in.transferTo(out)
    }

    val dataframe = spark.read.parquet(datalakePath)
    println(dataframe.count())

    spark.stop() 
  }
}



