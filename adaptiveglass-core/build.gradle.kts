import org.gradle.jvm.tasks.Jar
import org.jetbrains.kotlin.gradle.tasks.CInteropProcess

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
        namespace = "moe.rinn.adaptiveglass.core"
        compileSdk = libs.versions.android.compile.sdk.get().toInt()
        minSdk = libs.versions.android.min.sdk.get().toInt()
        buildToolsVersion = libs.versions.android.build.tools.get()
        withHostTest {}
    }

    val device = iosArm64()
    val simulator = iosSimulatorArm64()
    for ((target, sdk, triple) in listOf(
        Triple(device, "iphoneos", "arm64-apple-ios17.5"),
        Triple(simulator, "iphonesimulator", "arm64-apple-ios17.5-simulator"),
    )) {
        target.binaries.all {
            freeCompilerArgs += "-Xoverride-konan-properties=minVersion.ios=17.5"
        }
        val factory = layout.projectDirectory.file("src/native/GlassEffectFactory.swift")
        val builder = layout.projectDirectory.file("src/native/compile-factory.sh")
        val definition = layout.projectDirectory.file("src/native/GlassEffect.def")
        val headers = layout.projectDirectory.dir("src/native")
        val output = layout.buildDirectory.dir("native/${target.name}")
        val archive = output.map { it.file("libAdaptiveGlassEffect.a") }
        val compileFactory = tasks.register<Exec>("compileGlassFactory${target.name.replaceFirstChar(Char::uppercaseChar)}") {
            onlyIf { providers.systemProperty("os.name").get().startsWith("Mac") }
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
                onlyIf { providers.systemProperty("os.name").get().startsWith("Mac") }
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
            implementation("dev.shayxo.liquidglass:liquidglass:1.0.0")
        }
        commonTest.dependencies {
            implementation(kotlin("test"))
        }
        getByName("androidHostTest").dependencies {
            runtimeOnly(libs.androidx.activity.compose)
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
            name = "AdaptiveGlass Core"
            description = "Platform capability, backdrop and native interop for AdaptiveGlass"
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
