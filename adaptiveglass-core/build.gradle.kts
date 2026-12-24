import org.gradle.jvm.tasks.Jar
import org.jetbrains.kotlin.gradle.tasks.CInteropProcess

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
        namespace = "moe.rinn.adaptiveglass.core"
        compileSdk = libs.versions.android.compile.sdk.get().toInt()
        minSdk = libs.versions.android.min.sdk.get().toInt()
        buildToolsVersion = libs.versions.android.build.tools.get()
        androidResources.enable = true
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
            name = "AdaptiveGlass Core"
            description = "Platform capability, backdrop and native interop for AdaptiveGlass"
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

// Signing material is supplied only through the process environment. It is
// never read from gradle.properties or command-line arguments, which could be
// exposed in build scans, process listings or shell history.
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
