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
        exclusiveContent {
            forRepository {
                maven {
                    name = "AdaptiveGlassDistribution"
                    val repository = providers.gradleProperty("distributionRepository").orNull
                        ?: error("Set -PdistributionRepository or ORG_GRADLE_PROJECT_distributionRepository")
                    url = uri(repository)
                    require(url.scheme == "file") { "Use a filesystem Maven repository for this experiment" }
                    metadataSources { gradleMetadata() }
                }
            }
            filter { includeGroup("moe.rinn.adaptiveglass") }
        }
        google()
        mavenCentral {
            providers.gradleProperty("centralRepositoryUrl").orNull?.let { url = uri(it) }
        }
    }
}

rootProject.name = "AdaptiveGlassExternalConsumer"
include(":shared", ":androidApp")
