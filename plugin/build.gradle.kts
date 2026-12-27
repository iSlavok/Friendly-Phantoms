plugins {
    java
    // 2.x: its Modrinth modLoaders is free-form, so it can publish the plugin
    // loaders (bukkit/spigot/paper/purpur/folia) that older versions reject.
    id("me.modmuss50.mod-publish-plugin") version "2.2.1"
    // Adds `runServer`: downloads a Paper server and runs it with this plugin
    // loaded (EULA auto-accepted for the dev run). A one-click server for testing.
    id("xyz.jpenilla.run-paper") version "3.2.0"
}

java {
    toolchain { languageVersion = JavaLanguageVersion.of(21) }
}

// The plugin claims 1.13+, and those servers run Java 8: the shipped classes must be Java 8
// bytecode and may only use Java 8 and 1.13 API (--release 8 checks the former).
tasks.compileJava { options.release = 8 }

// Tests run on Java 21 against a current Paper API, which refuses a Java 8 consumer.
listOf("testCompileClasspath", "testRuntimeClasspath").forEach { name ->
    configurations.named(name) {
        attributes.attribute(TargetJvmVersion.TARGET_JVM_VERSION_ATTRIBUTE, 21)
    }
}

repositories {
    mavenCentral()
    maven("https://hub.spigotmc.org/nexus/content/repositories/snapshots/") { name = "spigot" }
    maven("https://oss.sonatype.org/content/repositories/snapshots/") { name = "sonatype" }
    maven("https://repo.papermc.io/repository/maven-public/") { name = "papermc" }
}

dependencies {
    // Compile against Spigot-API for maximum fork coverage (Bukkit ⊂ Spigot ⊂
    // Paper ⊂ Purpur), at the oldest supported version so nothing newer slips in.
    // Provided by the server at runtime — never bundled.
    compileOnly("org.spigotmc:spigot-api:1.13-R0.1-SNAPSHOT")

    // Tests: Mockito for the pure listener logic, MockBukkit for a load smoke test.
    // paper-api (superset of the Bukkit API) supplies the API classes for tests;
    // its version must match what MockBukkit-v1.21 targets (1.21.11) or MockBukkit
    // throws IncompatiblePaperVersionException on load.
    testImplementation("io.papermc.paper:paper-api:1.21.11-R0.1-SNAPSHOT")
    testImplementation("org.mockbukkit.mockbukkit:mockbukkit-v1.21:4.110.0")
    testImplementation("org.mockito:mockito-core:5.14.2")
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.4")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

group = property("maven_group") as String
version = "${property("mod_version")}+paper"
base { archivesName = "friendly-phantoms-plugin" }

tasks.test { useJUnitPlatform() }

tasks.processResources {
    inputs.property("version", project.version)
    filesMatching("plugin.yml") { expand("version" to project.version) }
}

tasks.jar {
    from(rootDir.resolve("../LICENSE")) {
        rename { "${it}_friendly-phantoms-plugin" }
    }
}

// What this jar claims, for scripts/smoke_server.py --plugin. Paper never released builds for
// 1.20.3, 1.21.2 and 26.1, so those cannot be tested there.
val paperVersions = providers.gradleProperty("paper_versions").get().split(",")
val writeCompatManifest by tasks.registering {
    val jarFile = tasks.jar.flatMap { it.archiveFile }
    val manifest = layout.buildDirectory.file("compat.json")
    val claimed = paperVersions
    inputs.property("claimed", claimed)
    inputs.property("jar", jarFile.map { it.asFile.absolutePath })
    outputs.file(manifest)
    doLast {
        val versions = claimed.joinToString(", ") { "\"$it\"" }
        manifest.get().asFile.writeText(
            """{"jar": "${jarFile.get().asFile.invariantSeparatorsPath}", "minecraft": [$versions]}""" + "\n",
        )
    }
}
tasks.assemble { dependsOn(writeCompatManifest) }

tasks.runServer {
    val mc = providers.gradleProperty("run_mc").getOrElse("1.21.8")
    minecraftVersion(mc)
    val parts = mc.split(".").map { it.toInt() } + 0
    val java = when {
        parts[0] >= 26 -> 25
        parts[1] > 20 || parts[1] == 20 && parts[2] >= 5 -> 21
        parts[1] >= 17 -> 17
        else -> 8
    }
    javaLauncher.set(javaToolchains.launcherFor { languageVersion.set(JavaLanguageVersion.of(java)) })
}

publishMods {
    file.set(tasks.named<Jar>("jar").flatMap { it.archiveFile })
    version.set(project.version.toString())
    changelog.set("See the GitHub release notes: https://github.com/iSlavok/Friendly-Phantoms/releases")
    type.set(me.modmuss50.mpp.ReleaseType.STABLE)
    displayName.set("Friendly Phantoms ${property("mod_version")} (Plugin)")
    modLoaders.addAll("bukkit", "spigot", "paper", "purpur", "folia")

    modrinth {
        projectId.set(providers.gradleProperty("modrinth_id"))
        accessToken.set(providers.environmentVariable("MODRINTH_TOKEN"))
        // Modrinth guesses when this is missing, and rejects projects over it. Server-side only;
        // players can join without the mod.
        environment.set(SERVER_ONLY)
        // Derived from paper_versions, never hand-written.
        minecraftVersionRange {
            start = paperVersions.first()
            end = paperVersions.last()
        }
    }
}
