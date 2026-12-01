import java.util.Properties

plugins {
    alias(libs.plugins.android.application)
    // AGP 9 ma wbudowaną obsługę Kotlina; dokładamy tylko kompilator Compose.
    alias(libs.plugins.kotlin.compose)
}

// Firebase: wtyczka google-services działa tylko, gdy w app/ leży google-services.json
// (pobrany z konsoli Firebase, jest w .gitignore). Bez niego aplikacja się buduje,
// ale nie dostaje pushy — ekran pokazuje wtedy ostrzeżenie.
if (file("google-services.json").exists()) {
    apply(plugin = "com.google.gms.google-services")
}

// ---------------------------------------------------------------- podpis wersji release
// Dane klucza NIGDY nie trafiają do repozytorium. Źródła (pierwsze znalezione wygrywa):
//  1. zmienne środowiskowe SIGNING_STORE_FILE, SIGNING_STORE_PASSWORD,
//     SIGNING_KEY_ALIAS, SIGNING_KEY_PASSWORD (GitHub Actions),
//  2. plik keystore.properties w katalogu gps-na-zadanie (lokalnie, jest w .gitignore).
// Bez nich release buduje się niepodpisany.
val signingProps = Properties().apply {
    val f = rootProject.file("keystore.properties")
    if (f.exists()) f.inputStream().use { load(it) }
}
fun signingValue(env: String, prop: String): String? =
    System.getenv(env)?.takeIf { it.isNotEmpty() } ?: signingProps.getProperty(prop)

val releaseStoreFile = signingValue("SIGNING_STORE_FILE", "storeFile")
val hasReleaseSigning = releaseStoreFile != null && file(releaseStoreFile).exists()

android {
    namespace = "pl.gpsnazadanie.app"
    // compileSdk = wersja API, z którą kompilujemy (wymagają jej nowe biblioteki);
    // targetSdk = 35 decyduje o zachowaniu aplikacji na telefonie.
    compileSdk {
        version = release(37) { minorApiLevel = 2 }
    }

    defaultConfig {
        applicationId = "pl.gpsnazadanie.app"
        minSdk = 26
        targetSdk = 35
        versionCode = 3
        versionName = "1.2"

        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"
    }

    signingConfigs {
        if (hasReleaseSigning) {
            create("release") {
                storeFile = file(releaseStoreFile!!)
                storePassword = signingValue("SIGNING_STORE_PASSWORD", "storePassword")
                keyAlias = signingValue("SIGNING_KEY_ALIAS", "keyAlias")
                keyPassword = signingValue("SIGNING_KEY_PASSWORD", "keyPassword")
            }
        }
    }

    buildTypes {
        release {
            isMinifyEnabled = true
            isShrinkResources = true
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"), "proguard-rules.pro")
            if (hasReleaseSigning) signingConfig = signingConfigs.getByName("release")
        }
    }

    buildFeatures {
        compose = true
        buildConfig = true
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    testOptions {
        unitTests {
            isIncludeAndroidResources = true
            all {
                // Zrzuty ekranu tylko na żądanie: ./gradlew testDebugUnitTest -Pscreenshots
                if (!project.hasProperty("screenshots")) it.exclude("**/ScreenshotTest*")
                it.systemProperty("screenshots.dir", "${rootProject.projectDir}/screenshots")
                it.systemProperty(
                    "robolectric.dependency.repo.url",
                    "https://maven-central.storage-download.googleapis.com/maven2",
                )
            }
        }
    }
}

dependencies {
    implementation(platform(libs.firebase.bom))
    implementation(libs.firebase.messaging)
    implementation(libs.play.services.location)
    implementation(libs.okhttp)
    implementation(libs.coroutines.play.services)
    implementation(libs.work.runtime)
    implementation(libs.security.crypto)
    implementation(libs.core.ktx)
    implementation(libs.activity.compose)
    implementation(libs.lifecycle.runtime.compose)

    implementation(platform(libs.compose.bom))
    implementation(libs.compose.ui)
    implementation(libs.compose.material3)
    implementation(libs.compose.ui.tooling.preview)
    debugImplementation(libs.compose.ui.tooling)

    testImplementation(libs.junit)
    // Prawdziwa implementacja org.json w testach JVM (w android.jar są tylko atrapy).
    testImplementation(libs.org.json)
    testImplementation(libs.robolectric)
    // Serwer HTTPS do testów wysyłki (nagłówki, kody odpowiedzi)
    testImplementation(libs.mockwebserver)
    testImplementation(libs.okhttp.tls)
    testImplementation(libs.work.testing)
    testImplementation(libs.androidx.test.core)

    // Testy na emulatorze (CI: Android 14 i 15)
    androidTestImplementation(libs.androidx.test.runner)
    androidTestImplementation(libs.androidx.test.rules)
    androidTestImplementation(libs.androidx.test.ext.junit)
    androidTestImplementation(libs.androidx.test.core)
    androidTestImplementation(libs.mockwebserver)
    androidTestImplementation(libs.okhttp.tls)
    testImplementation(libs.androidx.test.ext.junit)
    testImplementation(platform(libs.compose.bom))
    testImplementation(libs.compose.ui.test.junit4)
    debugImplementation(libs.compose.ui.test.manifest)
}
