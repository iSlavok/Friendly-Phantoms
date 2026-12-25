"""Phantoms next to a survival player; run by smoke_server.py on every version.

The mod (Fabric) and the plugin (Paper) are meant to behave the same, so both run this:

1. phantoms summoned above the player, one of them already hit by the player, never hurt it;
2. a phantom the player kills can still drop its membrane;
3. control: the protection is switched off and the same kind of phantom does hurt the player,
   so a setup in which phantoms could never attack cannot pass.

Neither the mod nor the plugin has a switch for players, so prepare() adds a small helper that
does it for step 3. NeoForge is not covered here.
"""
import os
import subprocess
import tempfile
import threading
import time
import uuid
import zipfile
from pathlib import Path

from smoke_server import Failure, java_binary

PLAYER = "Watcher"
QUIET_SECONDS = 15  # a vanilla phantom hits well within this; the control run prints how soon

# Fabric: flips the test seam in PhantomBehavior once the file "smoke-control" appears.
MOD = """
package smoke;
public final class Control implements net.fabricmc.api.ModInitializer {
    @Override public void onInitialize() {
        Thread thread = new Thread(() -> {
            try {
                while (!new java.io.File("smoke-control").exists()) Thread.sleep(50);
                Class.forName("online.slavok.PhantomBehavior", true, Control.class.getClassLoader())
                        .getField("friendly").setBoolean(null, false);
                System.out.println("SMOKE-CONTROL-ON");
            } catch (Exception e) {
                System.out.println("SMOKE-CONTROL-FAILED " + e);
            }
        });
        thread.setDaemon(true);
        thread.start();
    }
}
"""

# Paper: the console command disables the plugin under test.
PLUGIN = """
package smoke;
import org.bukkit.command.Command;
import org.bukkit.command.CommandSender;
import org.bukkit.plugin.Plugin;
public final class Control extends org.bukkit.plugin.java.JavaPlugin {
    @Override public boolean onCommand(CommandSender sender, Command command, String label, String[] args) {
        Plugin plugin = getServer().getPluginManager().getPlugin("FriendlyPhantoms");
        if (plugin != null && plugin.isEnabled()) {
            getServer().getPluginManager().disablePlugin(plugin);
            System.out.println("SMOKE-CONTROL-ON");
        }
        return true;
    }
}
"""

LOCK = threading.Lock()


def helper(dest, source, classpath, release, descriptor, text):
    """Compile one class and pack it with its descriptor into a jar."""
    with tempfile.TemporaryDirectory() as tmp:
        file = Path(tmp, "smoke", "Control.java")
        file.parent.mkdir()
        file.write_text(source)
        subprocess.run([java_binary(17).with_name("javac"), "--release", release, "-Xlint:-options",
                        "-proc:none", "-cp", os.pathsep.join(map(str, classpath)), "-d", tmp, file],
                       check=True)
        with zipfile.ZipFile(dest, "w") as jar:
            jar.write(Path(tmp, "smoke", "Control.class"), "smoke/Control.class")
            jar.writestr(descriptor, text)


def prepare(folder, platform, version):
    if platform == "paper":
        # By default Paper's phantoms ignore rested players, which would make "not attacked" prove
        # nothing. The option lives in paper.yml before 1.19 and in config/ since.
        (folder / "paper.yml").write_text(
            "world-settings:\n  default:\n    phantoms-only-attack-insomniacs: false\n")
        (folder / "config").mkdir(exist_ok=True)
        (folder / "config" / "paper-world-defaults.yml").write_text(
            "entities:\n  behavior:\n    phantoms-only-attack-insomniacs: false\n")
    with LOCK:
        if platform == "fabric":
            loader = [p for p in folder.rglob("*.jar") if "fabric-loader" in p.name]
            helper(folder / "mods" / "smoke-control.jar", MOD, loader, "17", "fabric.mod.json",
                   '{"schemaVersion": 1, "id": "smoke_control", "version": "1", '
                   '"entrypoints": {"main": ["smoke.Control"]}}')
        else:  # the API the plugin itself was compiled against, fetched by its Gradle build
            gradle = Path(os.environ.get("GRADLE_USER_HOME", Path.home() / ".gradle"))
            api = [p for p in gradle.glob("caches/modules-2/files-2.1/org.spigotmc/spigot-api/"
                                          "1.13-R0.1-SNAPSHOT/*/*.jar")
                   if not p.name.endswith(("-sources.jar", "-javadoc.jar"))]
            if not api:
                raise RuntimeError("spigot-api 1.13 is not in the Gradle cache; build the plugin first")
            helper(folder / "plugins" / "smoke-control.jar", PLUGIN, api[:1], "8", "plugin.yml",
                   "name: SmokeControl\nversion: '1'\nmain: smoke.Control\napi-version: '1.13'\n"
                   "commands:\n  smokecontrol: {}\n")


def scenario(ctx):
    def run(command):
        output = "\n".join(ctx.command(command))
        if "<--[HERE]" in output or "Unknown or incomplete command" in output:
            raise Failure(f"command failed: {command}\n{output}")
        return output

    def holds(condition):
        # The bare "execute if" answers differently across versions, and "run say" is chat, which
        # newer Paper delivers asynchronously; a scoreboard command reports at once.
        return "[probe]" in run(f"execute if {condition} run scoreboard players add #yes probe 1")

    def hurt():
        return holds(f"score {PLAYER} hurt matches 1..")

    def new_uuid():
        value = uuid.uuid4()
        number = int.from_bytes(value.bytes, "big")
        signed = [((number >> shift) & 0xFFFFFFFF ^ 0x80000000) - 0x80000000 for shift in (96, 64, 32, 0)]
        if ctx.key >= (1, 16):
            return str(value), "UUID:[I;{},{},{},{}]".format(*signed)
        half = lambda part: (part ^ 1 << 63) - (1 << 63)
        return str(value), f"UUIDMost:{half(number >> 64)}L,UUIDLeast:{half(number & (1 << 64) - 1)}L"

    def summon(offset, tag, nbt=""):
        run(f'execute at {PLAYER} run summon minecraft:phantom {offset} {{Tags:["{tag}"]{nbt}}}')

    def punch(tag, nbt):
        """Summon a phantom that stays put within reach, and left-click it."""
        identifier, uuid_nbt = new_uuid()
        bot.track(identifier)
        summon("~1.5 ~0.5 ~", tag, f",NoAI:1b,{uuid_nbt}{nbt}")
        ctx.ticks(10)
        bot.attack(identifier)

    # Falling blocks: sand in caves far below the player starts to fall when chunks load.
    others = ",".join(f"type=!minecraft:{kind}" for kind in
                      ("player", "phantom", "item", "experience_orb", "falling_block"))

    def only_phantoms():
        if not holds(f"entity @e[{others}]"):
            return True
        found = run(f"data get entity @e[{others},limit=1,sort=arbitrary]")
        print(f"  {ctx.version}: also in the world: {found[:3000]}", flush=True)
        return False

    bot = ctx.join(PLAYER)
    run("scoreboard objectives add probe dummy")
    # Nothing but the phantoms under test may hurt the player: spawn-monsters=false in
    # server.properties does not stop zombies from appearing at night on new versions.
    run("gamerule doMobSpawning false" if ctx.key < (1, 21, 11) else "gamerule minecraft:spawn_mobs false")
    for _ in range(5):  # a killed slime splits into smaller ones when its death animation ends
        run("kill @e[type=!minecraft:player]")
        ctx.ticks(25)
        if only_phantoms():
            break
    run("difficulty normal")
    run("time set 18000")  # phantoms burn in daylight
    run("scoreboard objectives add hurt minecraft.custom:minecraft.damage_taken")
    ctx.ticks(60)  # a player that just joined cannot be damaged

    # Phantoms overhead, one of which the player has hit: nobody attacks.
    punch("hit", "")
    ctx.eventually(lambda: not holds("entity @e[type=minecraft:phantom,tag=hit,nbt={Health:20.0f}]"),
                   "the player's hit damages the phantom")
    run("data merge entity @e[type=minecraft:phantom,tag=hit,limit=1] {NoAI:0b}")
    for offset in ("~ ~6 ~", "~4 ~8 ~"):
        summon(offset, "free")
    end = time.time() + QUIET_SECONDS
    while time.time() < end and not hurt():
        time.sleep(0.5)
    ctx.check(not hurt(), "a phantom hurt the player")
    ctx.check(only_phantoms(), "no other mob was around")
    for tag in ("hit", "free"):
        ctx.check(holds(f"entity @e[type=minecraft:phantom,tag={tag}]"),
                  f"the {tag} phantom was still there to attack")
    run("kill @e[type=minecraft:phantom]")

    # Membranes stay farmable. A kill drops zero or one, so try until one shows up.
    drop = 'entity @e[type=minecraft:item,nbt={Item:{id:"minecraft:phantom_membrane"}}]'
    kept = f'entity @a[name={PLAYER},nbt={{Inventory:[{{id:"minecraft:phantom_membrane"}}]}}]'
    for _ in range(30):
        punch("prey", ",Health:0.1f")
        ctx.ticks(5)
        if holds(drop) or holds(kept):
            break
    else:
        ctx.check(False, "30 phantoms killed by the player dropped no membrane")
    run("kill @e[type=minecraft:phantom]")
    ctx.check(not hurt(), "the player was hurt while killing phantoms")

    # Control: without the protection the same phantoms attack.
    if ctx.platform == "fabric":
        (ctx.folder / "smoke-control").touch()
    else:
        run("smokecontrol")
    ctx.wait_for("SMOKE-CONTROL-ON")
    for offset in ("~ ~6 ~", "~4 ~8 ~", "~-4 ~7 ~"):
        summon(offset, "control")
    started = time.time()
    ctx.eventually(hurt, "control: an unprotected player is attacked by phantoms", timeout=45)
    ctx.check(only_phantoms(), "control: only phantoms could have hurt the player")
    print(f"  {ctx.version}: control phantom hit after {time.time() - started:.1f}s", flush=True)
    run("kill @e[type=minecraft:phantom]")
    ctx.check(bot.kicked is None, f"the player stayed online ({bot.kicked})")
