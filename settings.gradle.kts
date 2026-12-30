pluginManagement {
    repositories {
        google()
        // Google's official mirror of Maven Central. The original limits how fast shared build machines may download.
        maven("https://maven-central.storage-download.googleapis.com/maven2/")
        gradlePluginPortal()
    }
}
dependencyResolutionManagement {
    repositoriesMode = RepositoriesMode.FAIL_ON_PROJECT_REPOS
    repositories {
        google()
        maven("https://maven-central.storage-download.googleapis.com/maven2/")
        mavenCentral()
    }
}
rootProject.name = "repairs-maintenance"
include(":core", ":app")
