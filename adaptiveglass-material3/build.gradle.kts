import org.gradle.jvm.tasks.Jar

plugins {
    alias(libs.plugins.kotlin.multiplatform)
    alias(libs.plugins.android.kmp.library)
    alias(libs.plugins.compose.multiplatform)
    alias(libs.plugins.compose.compiler)
    `maven-publish`
    `signing`
}

version = providers.gradleProperty("adaptiveglassVersion").get()

kotlin {
    explicitApi()
    @OptIn(org.jetbrains.kotlin.gradle.dsl.abi.ExperimentalAbiValidation::class)
    abiValidation {
        // Check the complete Android/Apple baseline on a macOS host.
        keepLocallyUnsupportedTargets.set(false)
    }

    android {
        namespace = "moe.rinn.adaptiveglass.material3"
        compileSdk = libs.versions.android.compile.sdk.get().toInt()
        minSdk = libs.versions.android.min.sdk.get().toInt()
        buildToolsVersion = libs.versions.android.build.tools.get()
    }

    for (target in listOf(iosArm64(), iosSimulatorArm64())) {
        target.compilations.getByName("main").compileTaskProvider.configure {
            compilerOptions.freeCompilerArgs.add("-Xklib-relative-path-base=${rootProject.projectDir.absolutePath}")
        }
    }

    sourceSets {
        commonMain.dependencies {
            api(project(":adaptiveglass-core"))
            implementation(libs.compose.foundation)
        }
        androidMain.dependencies {
            implementation(libs.compose.material3)
            implementation("dev.shayxo.liquidglass:liquidglass-material3:1.0.0")
        }
    }
}

tasks.withType<Jar>().configureEach {
    isPreserveFileTimestamps = false
    isReproducibleFileOrder = true
    from(rootProject.file("LICENSE")) { into("META-INF") }
    from(rootProject.file("NOTICE")) { into("META-INF") }
}

val licenses by tasks.registering(Zip::class) {
    archiveClassifier = "licenses"
    isPreserveFileTimestamps = false
    isReproducibleFileOrder = true
    from(rootProject.file("LICENSE"))
    from(rootProject.file("NOTICE"))
    from(rootProject.file("adaptiveglass-core/src/androidMain/assets/licenses/liquidglass")) {
        into("third-party/liquidglass")
    }
}

// Maven Central requires a javadoc JAR beside published artifacts. AdaptiveGlass
// is Kotlin Multiplatform, so this placeholder points at the repository docs.
// Each publication needs its own archive; a shared output collides during signing.
val javadocReadme = rootProject.file("docs/maven-central-javadoc/README.md")

publishing {
    repositories {
        maven {
            name = "Distribution"
            val repositoryUrl = providers.gradleProperty("distributionRepository").orElse(
                rootProject.layout.buildDirectory.dir("distribution-repository").map { it.asFile.absolutePath },
            ).get()
            val repositoryUri = uri(repositoryUrl)
            val allowRemote = providers.gradleProperty("allowRemoteDistributionRepository")
                .orNull?.toBooleanStrict() ?: false
            check(allowRemote || repositoryUri.scheme == "file") {
                "Refusing a non-file distributionRepository ($repositoryUri) without " +
                    "-PallowRemoteDistributionRepository=true; public publication is never implicit."
            }
            url = repositoryUri
        }
    }
    publications.withType<MavenPublication>().configureEach {
        if (name == "kotlinMultiplatform") artifact(licenses)
        val publicationName = name
        artifact(
            tasks.register<Jar>("${publicationName}JavadocJar") {
                archiveClassifier = "javadoc"
                archiveAppendix = publicationName
                from(javadocReadme)
            },
        )
        pom {
            name = "AdaptiveGlass Material 3"
            description = "Material 3 component module and Android delegate dependencies"
            url = "https://github.com/RinnMoe/AdaptiveGlass"
            licenses {
                license {
                    name = "Apache License, Version 2.0"
                    url = "https://www.apache.org/licenses/LICENSE-2.0.txt"
                    distribution = "repo"
                }
            }
            developers {
                developer {
                    id = "Rinn"
                    name = "Rinn"
                    email = "dev@rinn.moe"
                    url = "https://github.com/RinnMoe"
                }
            }
            scm {
                url = "https://github.com/RinnMoe/AdaptiveGlass"
                connection = "scm:git:https://github.com/RinnMoe/AdaptiveGlass.git"
                developerConnection = "scm:git:ssh://git@github.com/RinnMoe/AdaptiveGlass.git"
            }
        }
    }
}

// See adaptiveglass-core/build.gradle.kts: secrets come only from the process
// environment and are never accepted as Gradle properties or CLI arguments.
val signingKey = providers.environmentVariable("ADAPTIVEGLASS_SIGNING_KEY").orNull
val signingPassword = providers.environmentVariable("ADAPTIVEGLASS_SIGNING_PASSWORD").orElse("").get()
val signingRequired = providers.gradleProperty("releaseSigningRequired")
    .orNull?.toBooleanStrict() ?: false
if (signingRequired && signingKey.isNullOrBlank()) {
    error("Release signing is required but ADAPTIVEGLASS_SIGNING_KEY is not set")
}
if (!signingKey.isNullOrBlank()) {
    signing {
        useInMemoryPgpKeys(signingKey, signingPassword)
        sign(publishing.publications)
    }
}
