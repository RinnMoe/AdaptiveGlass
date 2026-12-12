import org.gradle.jvm.tasks.Jar

plugins {
    alias(libs.plugins.kotlin.multiplatform)
    alias(libs.plugins.android.kmp.library)
    alias(libs.plugins.compose.multiplatform)
    alias(libs.plugins.compose.compiler)
    `maven-publish`
}

version = "0.0.0-rin45.1"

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
    from(rootProject.file("LICENSE")) { into("META-INF") }
}

val licenses by tasks.registering(Zip::class) {
    archiveClassifier = "licenses"
    from(rootProject.file("LICENSE"))
    from(rootProject.file("adaptiveglass-core/src/androidMain/assets/licenses/liquidglass")) {
        into("third-party/liquidglass")
    }
}

publishing {
    repositories {
        maven {
            name = "Distribution"
            url = uri(providers.gradleProperty("distributionRepository").orElse(
                rootProject.layout.buildDirectory.dir("distribution-repository").map { it.asFile.absolutePath },
            ).get())
        }
    }
    publications.withType<MavenPublication>().configureEach {
        if (name == "kotlinMultiplatform") artifact(licenses)
        pom {
            name = "AdaptiveGlass Material 3"
            description = "Material 3 component module and Android delegate dependencies"
            licenses {
                license {
                    name = "Apache License, Version 2.0"
                    url = "https://www.apache.org/licenses/LICENSE-2.0.txt"
                    distribution = "repo"
                }
            }
        }
    }
}
