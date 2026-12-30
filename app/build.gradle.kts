import org.gradle.api.tasks.testing.logging.TestExceptionFormat

plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.kotlin.compose)
    alias(libs.plugins.ksp)
}

// The real signing key lives outside this public repo (docs/SECURITY.md). Without it a build still works,
// but Android treats it as a different app and won't install it over a signed one.
val keystore = providers.environmentVariable("RM_KEYSTORE_FILE")

android {
    namespace = "app.repairs"
    compileSdk { version = release(37) { minorApiLevel = 2 } }

    defaultConfig {
        applicationId = "app.repairs"
        minSdk = 34
        targetSdk = 36
        versionCode = 1
        versionName = "0.1"
    }
    signingConfigs {
        if (keystore.isPresent) {
            create("daniel") {
                storeFile = file(keystore.get())
                storePassword = providers.environmentVariable("RM_KEYSTORE_PASSWORD").get()
                keyAlias = "repairs"
                keyPassword = storePassword
            }
        }
    }
    buildTypes {
        release {
            isMinifyEnabled = false
            signingConfig = signingConfigs.findByName("daniel") ?: signingConfigs.getByName("debug")
            // Pixel 9 Pro only.
            ndk { abiFilters += "arm64-v8a" }
        }
        debug {
            applicationIdSuffix = ".debug"
            ndk { abiFilters += listOf("arm64-v8a", "x86_64") }
        }
    }
    buildFeatures { compose = true }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    androidResources { noCompress += listOf("filamat", "ktx") }
    packaging { resources.excludes += "/META-INF/{AL2.0,LGPL2.1}" }
    testOptions { unitTests.isIncludeAndroidResources = true }
}

ksp { arg("room.schemaLocation", "$projectDir/schemas") }

/** Packs content/ into the app, plus an index. The sample is included until there is a real model. */
abstract class PackContent : DefaultTask() {
    @get:InputFiles @get:PathSensitive(PathSensitivity.RELATIVE)
    abstract val content: ConfigurableFileCollection
    @get:InputFiles @get:PathSensitive(PathSensitivity.RELATIVE)
    abstract val samples: ConfigurableFileCollection
    @get:Input abstract val withSample: Property<Boolean>
    @get:OutputDirectory abstract val out: DirectoryProperty
    @get:Inject abstract val fs: FileSystemOperations

    @TaskAction fun pack() {
        val models = content.files.filter { it.name == "model.json" }
            .ifEmpty { samples.files.filter { it.name == "model.json" } }
            .let { found -> if (withSample.get()) (found + samples.files.filter { it.name == "model.json" }).distinct() else found }
            .map { it.parentFile }.sortedBy { it.path }
        fs.delete { delete(out) }
        for (dir in models) fs.copy { from(dir); into(out.dir("content/${dir.parentFile.name}/${dir.name}")) }
        out.file("content/index.txt").get().asFile.apply { parentFile.mkdirs() }
            .writeText(models.joinToString("\n") { "${it.parentFile.name}/${it.name}" })
    }
}

androidComponents {
    onVariants { variant ->
        val pack = tasks.register<PackContent>("pack${variant.name.replaceFirstChar { it.uppercase() }}Content") {
            content.from(rootProject.fileTree("content"))
            samples.from(rootProject.fileTree("samples"))
            withSample = variant.buildType == "debug"
        }
        variant.sources.assets?.addGeneratedSourceDirectory(pack, PackContent::out)
    }
}

dependencies {
    implementation(project(":core"))
    implementation(platform(libs.compose.bom))
    implementation(libs.compose.ui)
    implementation(libs.compose.material3)
    implementation(libs.androidx.core)
    implementation(libs.androidx.activity.compose)
    implementation(libs.androidx.lifecycle.compose)
    implementation(libs.androidx.work)
    implementation(libs.androidx.room.runtime)
    implementation(libs.androidx.room.ktx)
    ksp(libs.androidx.room.compiler)
    implementation(libs.coroutines.android)
    implementation(libs.filament)
    implementation(libs.filament.gltfio)
    implementation(libs.filament.utils)

    testImplementation(libs.junit)
    testImplementation(libs.robolectric)
    testImplementation(libs.roborazzi)
    testImplementation(libs.roborazzi.compose)
    testImplementation(platform(libs.compose.bom))
    testImplementation(libs.compose.ui.test)
    testImplementation(libs.coroutines.test)
    testImplementation(libs.androidx.work.testing)
    debugImplementation(libs.compose.ui.test.manifest)
}

tasks.withType<Test>().configureEach {
    maxHeapSize = "3g"
    systemProperty("robolectric.graphicsMode", "NATIVE")
    systemProperty("robolectric.pixelCopyRenderMode", "hardware")
    systemProperty("repo.root", rootDir.path)
    systemProperty("robolectric.dependency.repo.url", "https://maven-central.storage-download.googleapis.com/maven2")
    systemProperty("robolectric.dependency.repo.id", "mirror")
    // The real 3D picture in screenshots needs tools/preview/setup.sh to have run. Without it they show a gray box.
    inputs.property("preview", providers.environmentVariable("PREVIEW_HOME").orElse(""))
    // ScreenshotTest the screens to app/build/screenshots.
    systemProperty("roborazzi.test.record", "true")
    outputs.dir(layout.buildDirectory.dir("screenshots"))
    testLogging { events("failed"); exceptionFormat = TestExceptionFormat.FULL }
}
