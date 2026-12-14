package fr.cytech.integration
import java.nio.file.{Files, Paths, StandardCopyOption}
import java.net.URI
import scala.util.Using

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
  }
}



