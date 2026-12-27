# Friendly Phantoms

**Phantoms will no longer annoy you, but you can still get their membranes.**

A tiny mod (and server plugin): phantoms stop targeting and attacking players.
They still spawn and can be killed, so phantom membranes remain farmable.

Ships as:

- **Fabric / Quilt** mod: Minecraft 1.18 - 26.4.1, one jar per band of versions.
  Quilt Loader has no build for 26.4 yet, so those are Fabric only. Quilt itself is not tested.
- **NeoForge** mod: Minecraft 1.20.5 - 1.20.6 and 1.21 - 1.21.8.
- **Server plugin**: one Java 8 jar for Bukkit / Spigot / Paper / Purpur / Folia, 1.13 - 26.4.1.

There are no commands and no settings. Paper by default already lets phantoms ignore players
who slept recently (`phantoms-only-attack-insomniacs`); this protects everyone.

The mods build from one shared source via
[Stonecutter](https://stonecutter.kikugie.dev/) (Fabric with Fabric Loom,
NeoForge with ModDevGradle). ModMenu is optional (Fabric only).

## Build and check

Needs JDK 17, 21 and 25; the server tests of Paper 1.13 - 1.16.5 also need JDK 8.

```
./gradlew build            # every mod version, with game tests
./gradlew -p plugin build  # the plugin, a standalone build
scripts/check.sh           # both, plus a link check of every claimed Minecraft version
scripts/check.sh --smoke   # the above, then a real server of every version with a scripted player
```

The link check and the server tests cover the Fabric mod and the plugin. NeoForge is only
built: nothing here starts it on a server per version.

## Running locally

**Mods — client & server (top-right Run dropdown).** Fabric Loom / ModDevGradle
auto-generate IntelliJ run configurations for the **active** version — look in the
Run/Debug dropdown (top-right) for **Minecraft Client** / **Minecraft Server**
(or **NeoForge Client/Server** when a NeoForge node is active). Switch which
version is active with the Stonecutter version switcher (IntelliJ Stonecutter
panel, or `./gradlew "Set active project to <version>"`) and reload Gradle; the
configs follow the active version.

Equivalent Gradle tasks (Gradle tool window → *friendly-phantoms → Tasks*):

- `runActiveClient` / `runActiveServer` (group **friendly phantoms**) — the active
  version's client/server, Fabric *or* NeoForge.
- A specific version without switching: its node task, e.g. `:1.21.8:runClient`,
  `:1.20.6-neoforge:runServer`, `:26.2:runClient`.
- NeoForge `:<node>:runGameTestServer` — headless smoke that loads the mod and exits.

**Plugin — server (Gradle tool window).** The plugin is an included build, so it
appears in the Gradle tool window as **friendly-phantoms-plugin** → *Tasks → run
paper → runServer* (double-click to run). It downloads a Paper server and runs it
with the plugin loaded (EULA auto-accepted for the dev run). From a terminal:
`./gradlew -p plugin runServer`. Change the Minecraft version with
`-Prun_mc=1.20.6`; the same jar also runs on Spigot/Purpur/Folia. Plugins are
server-side only — no client.

**Seeing the effect in-game** (any client/server):

```
/gamerule doDaylightCycle false
/time set night
/summon minecraft:phantom ~ ~8 ~
```

A vanilla phantom dives and attacks; a friendly one circles but never attacks.
Hit it to confirm membranes still drop.
