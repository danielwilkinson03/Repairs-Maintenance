import org.gradle.api.tasks.testing.logging.TestExceptionFormat

plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.kotlin.compose)
    alias(libs.plugins.ksp)
}

// The real signing key lives outside this public repo (docs/SECURITY.md). Without it a build still works,
// but Android treats it as a different app and won't install it over a signed one.
val keystore = providers.environmentVariable("RM_KEYSTORE_FILE")

// The online copy's address, kept out of this public repo (docs/CONNECTOR.md). Without it the app has no syncing.
val syncAddress = providers.environmentVariable("RM_SYNC_ADDRESS").getOrElse("")
require(syncAddress.isEmpty() || Regex("https://[a-z0-9.-]+").matches(syncAddress)) { "RM_SYNC_ADDRESS must look like https://example.com" }
require(!keystore.isPresent || syncAddress.isNotEmpty()) { "A build Daniel installs needs RM_SYNC_ADDRESS, or his syncing would stop." }

android {
    namespace = "app.repairs"
    compileSdk { version = release(37) { minorApiLevel = 2 } }

    defaultConfig {
        applicationId = "app.repairs"
        minSdk = 34
        targetSdk = 36
        versionCode = 4
        versionName = "0.4"
        buildConfigField("String", "SYNC_ADDRESS", "\"$syncAddress\"")
        manifestPlaceholders["syncHost"] = syncAddress.removePrefix("https://").ifEmpty { "sync.invalid" }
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
    buildFeatures { compose = true; buildConfig = true }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    androidResources { noCompress += listOf("filamat", "ktx") }
    packaging { resources.excludes += "/META-INF/{AL2.0,LGPL2.1}" }
    testOptions { unitTests.isIncludeAndroidResources = true }
}

ksp { arg("room.schemaLocation", "$projectDir/schemas") }

/** Packs content/ and samples/ into the app, plus an index that marks the samples. */
abstract class PackContent : DefaultTask() {
    @get:InputFiles @get:PathSensitive(PathSensitivity.RELATIVE)
    abstract val content: ConfigurableFileCollection
    @get:InputFiles @get:PathSensitive(PathSensitivity.RELATIVE)
    abstract val samples: ConfigurableFileCollection
    @get:OutputDirectory abstract val out: DirectoryProperty
    @get:Inject abstract val fs: FileSystemOperations

    @TaskAction fun pack() {
        fun folders(files: FileCollection) = files.files.filter { it.name == "model.json" }.map { it.parentFile }.sortedBy { it.path }
        val real = folders(content)
        val extra = folders(samples)
        fs.delete { delete(out) }
        for (dir in real + extra) fs.copy { from(dir); into(out.dir("content/${dir.parentFile.name}/${dir.name}")) }
        fun name(dir: File) = "${dir.parentFile.name}/${dir.name}"
        out.file("content/index.txt").get().asFile.apply { parentFile.mkdirs() }
            .writeText((real.map(::name) + extra.map { "sample ${name(it)}" }).joinToString("\n"))
    }
}

androidComponents {
    onVariants { variant ->
        val pack = tasks.register<PackContent>("pack${variant.name.replaceFirstChar { it.uppercase() }}Content") {
            content.from(rootProject.fileTree("content"))
            samples.from(rootProject.fileTree("samples"))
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
