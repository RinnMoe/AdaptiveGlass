plugins {
    alias(libs.plugins.kotlin.multiplatform)
    alias(libs.plugins.android.kmp.library)
    alias(libs.plugins.compose.multiplatform)
    alias(libs.plugins.compose.compiler)
}

kotlin {
    android {
        namespace = "moe.rinn.adaptiveglass.consumer.shared"
        compileSdk = libs.versions.android.compile.sdk.get().toInt()
        minSdk = libs.versions.android.min.sdk.get().toInt()
        buildToolsVersion = libs.versions.android.build.tools.get()
    }
    listOf(iosArm64(), iosSimulatorArm64()).forEach { target ->
        target.binaries.framework {
            baseName = "DistributionConsumerShared"
            isStatic = true
            freeCompilerArgs += "-Xoverride-konan-properties=minVersion.ios=17.5"
            binaryOption("bundleId", "moe.rinn.adaptiveglass.consumer.framework")
        }
    }

    sourceSets {
        commonMain.dependencies {
            implementation("moe.rinn.adaptiveglass:distribution-spike:0.0.0-rin44.1")
            implementation(libs.compose.runtime)
            implementation(libs.compose.foundation)
            implementation(libs.compose.ui)
            implementation(libs.compose.material3)
        }
    }
}
