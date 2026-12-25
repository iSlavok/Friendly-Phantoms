pluginManagement {
    repositories {
        maven("https://maven.fabricmc.net/") { name = "Fabric" }
        maven("https://maven.neoforged.net/releases/") { name = "NeoForged" }
        maven("https://maven.kikugie.dev/releases") { name = "KikuGie" }
        gradlePluginPortal()
        mavenCentral()
    }
}

plugins {
    id("dev.kikugie.stonecutter") version "0.10.1"
}

stonecutter {
    kotlinController = true
    centralScript = "build.gradle.kts"
    create(rootProject) {
        // Anchor versions. Stonecutter builds one jar per node; a single jar covers
        // a whole range of Minecraft versions because the mixin targets stable
        // intermediary names. Add versions here as the matrix grows.
        // Yarn-mapped Fabric versions share the central build.gradle.kts.
        versions("1.18.2", "1.19.4", "1.20.4", "1.20.6", "1.21.8")
        // NeoForge nodes (Mojang-mapped, own build script). NeoForge exists only
        // for 1.20.2+; these share the mod source via source-set excludes. 1.20.4
        // is Fabric-only (NeoForge there predates a stable neoforge.mods.toml).
        version("1.20.6-neoforge", "1.20.6").buildscript = "build.neoforge.gradle.kts"
        version("1.21.8-neoforge", "1.21.8").buildscript = "build.neoforge.gradle.kts"
        // Minecraft 26+ is unobfuscated: different Loom plugin + no mappings, so it
        // uses a dedicated build script and needs JDK 25 (the daemon is pinned to it in
        // gradle/gradle-daemon-jvm.properties). Fail loudly on anything older: quietly
        // leaving these nodes out would make a release that is missing versions.
        check(JavaVersion.current() >= JavaVersion.VERSION_25) {
            "Building every version needs a JDK 25 Gradle daemon, this is ${JavaVersion.current()}"
        }
        for (mc in listOf("26.1.2", "26.2", "26.3", "26.4.1")) {
            version(mc, mc).buildscript = "build.unobfuscated.gradle.kts"
        }
        vcsVersion = "1.21.8"
    }
}

rootProject.name = "friendly-phantoms"

// The server plugin is a separate Gradle build (its own settings), kept out of
// the Stonecutter version grid. Include it as a composite build so the IDE lists
// its tasks (e.g. runServer) alongside the mod. It is NOT wired into the root
// `build`; CI still builds it in isolation via `./gradlew -p plugin`.
includeBuild("plugin")
