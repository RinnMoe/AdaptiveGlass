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
        androidMain.dependencies {
            // The probe calls the upstream API directly; the publication audit checks runtime propagation.
            implementation("dev.shayxo.liquidglass:liquidglass-material3:1.0.0")
        }
        commonMain.dependencies {
            implementation("moe.rinn.adaptiveglass:adaptiveglass-core:0.0.0-rin45.1")
            implementation("moe.rinn.adaptiveglass:adaptiveglass-material3:0.0.0-rin45.1")
            implementation(libs.compose.runtime)
            implementation(libs.compose.foundation)
            implementation(libs.compose.ui)
            implementation(libs.compose.material3)
        }
    }
}
