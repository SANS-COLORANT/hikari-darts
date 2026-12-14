// Appli Android HIKARI DARTS : l'interface web de la tablette (dossier web/ du dépôt), embarquée,
// reliée à la borne en Bluetooth. Aucune bibliothèque externe : seulement le SDK Android.
plugins {
    id("com.android.application")
}

// Le dossier web/ du dépôt est copié dans l'APK à chaque compilation : une seule source pour l'interface.
val webAssets = layout.buildDirectory.dir("generated/hikari-assets").get().asFile
val copyWeb = tasks.register<Sync>("copyWeb") {
    from(rootProject.file("../web"))
    into(File(webAssets, "web"))
}

val run = (System.getenv("GITHUB_RUN_NUMBER") ?: "1").toInt()

android {
    namespace = "fr.hikari.darts"
    compileSdk = 35

    defaultConfig {
        applicationId = "fr.hikari.darts"
        minSdk = 26
        targetSdk = 35
        versionCode = run
        versionName = "1.0.$run"
    }

    signingConfigs {
        // clé de débogage standard d'Android (mots de passe publics « android ») gardée dans le dépôt :
        // chaque nouvelle version s'installe par-dessus la précédente
        getByName("debug") {
            storeFile = file("debug.keystore")
            storePassword = "android"
            keyAlias = "androiddebugkey"
            keyPassword = "android"
        }
    }

    buildTypes {
        release {
            isMinifyEnabled = false
            signingConfig = signingConfigs.getByName("debug")
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    sourceSets["main"].assets.srcDir(webAssets)

    lint {
        checkReleaseBuilds = false
        abortOnError = false
    }
}

tasks.named("preBuild") { dependsOn(copyWeb) }
