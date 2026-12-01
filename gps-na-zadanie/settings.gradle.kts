pluginManagement {
    repositories {
        google()
        mavenCentral()
        gradlePluginPortal()
    }
}
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        google()
        // Oficjalny mirror Maven Central od Google: repo.maven.apache.org potrafi czasowo
        // odrzucać pobrania (HTTP 429). Oryginał zostaje jako zapas.
        maven("https://maven-central.storage-download.googleapis.com/maven2")
        mavenCentral()
    }
}
rootProject.name = "GpsNaZadanie"
include(":app")
