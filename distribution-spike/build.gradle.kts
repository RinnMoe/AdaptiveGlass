import org.gradle.jvm.tasks.Jar
import org.jetbrains.kotlin.gradle.tasks.CInteropProcess

plugins {
    alias(libs.plugins.kotlin.multiplatform)
    alias(libs.plugins.android.kmp.library)
    alias(libs.plugins.compose.multiplatform)
    alias(libs.plugins.compose.compiler)
    `maven-publish`
}

group = "moe.rinn.adaptiveglass"
version = "0.0.0-rin44.1"

kotlin {
    android {
        namespace = "moe.rinn.adaptiveglass.distribution"
        compileSdk = libs.versions.android.compile.sdk.get().toInt()
        minSdk = libs.versions.android.min.sdk.get().toInt()
        buildToolsVersion = libs.versions.android.build.tools.get()
        androidResources.enable = true
    }

    val device = iosArm64()
    val simulator = iosSimulatorArm64()
    for ((target, sdk, triple) in listOf(
        Triple(device, "iphoneos", "arm64-apple-ios17.5"),
        Triple(simulator, "iphonesimulator", "arm64-apple-ios17.5-simulator"),
    )) {
        val factory = rootProject.layout.projectDirectory.file("iosApp/GlassEffectFactory.swift")
        val builder = layout.projectDirectory.file("src/native/compile-factory.sh")
        val definition = layout.projectDirectory.file("src/native/GlassEffect.def")
        val headers = layout.projectDirectory.dir("src/native")
        val output = layout.buildDirectory.dir("native/${target.name}")
        val archive = output.map { it.file("libAdaptiveGlassEffect.a") }
        val compileFactory = tasks.register<Exec>("compileGlassFactory${target.name.replaceFirstChar(Char::uppercaseChar)}") {
            inputs.files(factory, builder)
            inputs.property("developerDir", providers.environmentVariable("DEVELOPER_DIR").orElse(""))
            outputs.file(archive)
            commandLine("bash", builder.asFile, sdk, triple, factory.asFile, output.get().asFile)
        }

        val main = target.compilations.getByName("main")
        main.compileTaskProvider.configure {
            compilerOptions.freeCompilerArgs.add("-Xklib-relative-path-base=${rootProject.projectDir.absolutePath}")
        }
        val interop = main.cinterops.create("glassEffect") {
            definitionFile.set(definition)
            includeDirs(headers.asFile)
            // The search path is a build argument. The .def is copied into the KLIB manifest.
            extraOpts("-libraryPath", output.get().asFile.absolutePath)
        }
        tasks.withType<CInteropProcess>().configureEach {
            if (name == interop.interopProcessingTaskName) {
                dependsOn(compileFactory)
                inputs.file(archive)
                inputs.file(headers.file("GlassEffectFactory.h"))
            }
        }
    }

    sourceSets {
        commonMain.dependencies {
            api(libs.compose.runtime)
            api(libs.compose.ui)
        }
        androidMain.dependencies {
            implementation(libs.compose.foundation)
            implementation(libs.compose.material3)
            implementation("dev.shayxo.liquidglass:liquidglass:1.0.0")
            implementation("dev.shayxo.liquidglass:liquidglass-material3:1.0.0")
        }
        iosMain {
            kotlin.srcDir(rootProject.file("platform/apple/kotlin"))
            dependencies { implementation(libs.compose.foundation) }
        }
    }
}

tasks.withType<Jar>().configureEach {
    from(rootProject.file("LICENSE")) { into("META-INF") }
}

val licenses by tasks.registering(Zip::class) {
    archiveClassifier = "licenses"
    from(rootProject.file("LICENSE"))
    from(rootProject.file("androidApp/src/main/assets/licenses/liquidglass")) {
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
            name = "AdaptiveGlass distribution spike"
            description = "Temporary external-consumer experiment for RIN-44"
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
