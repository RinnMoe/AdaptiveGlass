pluginManagement {
    repositories {
        google()
        mavenCentral {
            providers.gradleProperty("centralRepositoryUrl").orNull?.let { url = uri(it) }
        }
        gradlePluginPortal()
    }
}

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        google()
        mavenCentral {
            providers.gradleProperty("centralRepositoryUrl").orNull?.let { url = uri(it) }
        }
    }
}

rootProject.name = "AdaptiveGlass"
include(":sample", ":androidApp", ":adaptiveglass-core", ":adaptiveglass-material3")
