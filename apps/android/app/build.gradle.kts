import java.util.Properties

plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.kotlin.android)
    alias(libs.plugins.kotlin.compose)
}

// Push (FCM): el plugin solo se aplica si `app/google-services.json` existe (no está en el repo; ver README).
// Sin el archivo el proyecto compila igual y la app corre sin push.
if (file("google-services.json").exists()) {
    apply(plugin = "com.google.gms.google-services")
}

// Para apuntar a la web local: ./gradlew assembleDebug -PbaseUrl=http://10.0.2.2:8000
val baseUrl = (project.findProperty("baseUrl") as String?) ?: "https://ahilallevas.com"

// Cliente OAuth «Web» de Google (el id que el servidor ya usa). Vacío = sin botón de Google.
// ./gradlew assembleDebug -PgoogleWebClientId=xxx.apps.googleusercontent.com
val googleWebClientId = (project.findProperty("googleWebClientId") as String?) ?: ""

// Google Maps key for the outing map background: only from local.properties (gitignored), never in the repo.
// Missing key = no map (the dark background shows), and the build still works.
val mapsApiKey: String = run {
    val f = rootProject.file("local.properties")
    val props = Properties()
    if (f.exists()) f.inputStream().use { props.load(it) }
    props.getProperty("MAPS_API_KEY", "").trim()
}

// Play upload key: local.properties RELEASE_SIGNING = path to a properties file outside the repo
// (storeFile, storePassword, keyAlias, keyPassword). Missing = the release build is unsigned.
val releaseSigning: Properties? = run {
    val f = rootProject.file("local.properties")
    val props = Properties()
    if (f.exists()) f.inputStream().use { props.load(it) }
    props.getProperty("RELEASE_SIGNING")?.let { file(it) }?.takeIf { it.exists() }
        ?.let { s -> Properties().also { p -> s.inputStream().use { p.load(it) } } }
}

// Every Play upload needs a higher versionCode: ./gradlew bundleRelease -PversionCode=2 -PversionName=1.1.1
val appVersionCode = (project.findProperty("versionCode") as String?)?.toInt() ?: 1
val appVersionName = (project.findProperty("versionName") as String?) ?: "1.1.0"

android {
    namespace = "com.ahilallevas.app"
    compileSdk = 36

    defaultConfig {
        applicationId = "com.ahilallevas.app"
        minSdk = 26
        targetSdk = 36
        versionCode = appVersionCode
        versionName = appVersionName
        manifestPlaceholders["MAPS_API_KEY"] = mapsApiKey
        buildConfigField("boolean", "HAS_MAPS_KEY", (mapsApiKey.isNotEmpty()).toString())
        buildConfigField("String", "BASE_URL", "\"$baseUrl\"")
        buildConfigField("String", "GOOGLE_WEB_CLIENT_ID", "\"$googleWebClientId\"")
    }

    signingConfigs {
        releaseSigning?.let { p ->
            create("release") {
                storeFile = file(p.getProperty("storeFile"))
                storePassword = p.getProperty("storePassword")
                keyAlias = p.getProperty("keyAlias")
                keyPassword = p.getProperty("keyPassword")
            }
        }
    }

    buildTypes {
        release {
            isMinifyEnabled = true
            isShrinkResources = true
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"), "proguard-rules.pro")
            signingConfigs.findByName("release")?.let { signingConfig = it }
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
}

kotlin {
    compilerOptions {
        jvmTarget.set(org.jetbrains.kotlin.gradle.dsl.JvmTarget.JVM_17)
    }
}

dependencies {
    implementation(libs.androidx.core.ktx)
    implementation(libs.androidx.core.splashscreen)
    implementation(libs.androidx.activity.compose)
    implementation(platform(libs.androidx.compose.bom))
    implementation(libs.androidx.compose.ui)
    implementation(libs.androidx.compose.foundation)
    implementation(libs.androidx.compose.material3)
    implementation(libs.kotlinx.coroutines.android)
    implementation(libs.androidx.credentials)
    implementation(libs.androidx.credentials.play)
    implementation(libs.googleid)
    implementation(libs.play.services.location)
    implementation(libs.play.services.maps)
    implementation(libs.maps.compose)
    implementation(libs.androidx.work.runtime.ktx)
    implementation(libs.androidx.webkit)
    implementation(libs.androidx.swiperefreshlayout)
    implementation(platform(libs.firebase.bom))
    implementation(libs.firebase.messaging)
    implementation(libs.health.connect)
    testImplementation(libs.junit)
    testImplementation("org.json:json:20240303") // org.json real (en la JVM el de Android es un molde)
}

// The GPS fixtures shared with iOS live outside this module (apps/shared/gps_fixtures); editing one reruns the tests.
tasks.withType<Test>().configureEach {
    inputs.dir("../../shared/gps_fixtures")
}
