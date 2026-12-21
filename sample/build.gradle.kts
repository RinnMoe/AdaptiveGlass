plugins {
    alias(libs.plugins.kotlin.multiplatform)
    alias(libs.plugins.android.kmp.library)
    alias(libs.plugins.compose.multiplatform)
    alias(libs.plugins.compose.compiler)
}

kotlin {
    android {
        namespace = "moe.rinn.adaptiveglass.sample"
        compileSdk = libs.versions.android.compile.sdk.get().toInt()
        minSdk = libs.versions.android.min.sdk.get().toInt()
        buildToolsVersion = libs.versions.android.build.tools.get()
        withHostTest {}
    }

    listOf(iosArm64(), iosSimulatorArm64()).forEach { target ->
        target.binaries.framework {
            baseName = "AdaptiveGlassSample"
            isStatic = true
            freeCompilerArgs += "-Xoverride-konan-properties=minVersion.ios=17.5"
            binaryOption("bundleId", "moe.rinn.adaptiveglass.sample.framework")
        }
    }

    sourceSets {
        commonMain.dependencies {
            implementation(project(":adaptiveglass-core"))
            implementation(project(":adaptiveglass-material3"))
            implementation(libs.compose.runtime)
            implementation(libs.compose.foundation)
            implementation(libs.compose.ui)
            implementation(libs.compose.material3)
        }
        commonTest.dependencies {
            implementation(kotlin("test"))
        }
        androidMain.dependencies {
            implementation(libs.androidx.activity.compose)
        }
    }
}
