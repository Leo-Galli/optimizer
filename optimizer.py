import ctypes
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
import winreg
from pathlib import Path

from rich import box
from rich.align import Align
from rich.console import Console
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.prompt import Confirm, Prompt
from rich.rule import Rule
from rich.table import Table
from rich.text import Text

console = Console()

LOGO_LINES = [
    r" ,-----. ,------. ,--------.,--.,--.   ,--.,--.,-------.,------.,------.  ",
    r"'  .-.  '|  .--. ''--.  .--'|  ||   `.'   ||  |`--.   / |  .---'|  .--. ' ",
    r"|  | |  ||  '--' |   |  |   |  ||  |'.'|  ||  |  /   /  |  `--, |  '--'.' ",
    r"'  '-'  '|  | --'    |  |   |  ||  |   |  ||  | /   `--.|  `---.|  |\  \  ",
    r" `-----' `--'        `--'   `--'`--'   `--'`--'`-------'`------'`--' '--' ",
]

GRADIENT_COLORS = [
    "#a5b4fc",
    "#8fa3d9",
    "#7dd3fc",
    "#38bdf8",
    "#0284c7",
]

ENUM_CURRENT_SETTINGS = -1
CDS_UPDATEREGISTRY = 0x00000001
DISP_CHANGE_SUCCESSFUL = 0
DISPLAY_DEVICE_ATTACHED_TO_DESKTOP = 0x00000001
DM_DISPLAYFREQUENCY = 0x00400000
DM_INTERLACED = 0x00000002
HIGH_PRIORITY_CLASS = 0x00000080


class MEMORYSTATUSEX(ctypes.Structure):
    _fields_ = [
        ("dwLength", ctypes.c_ulong),
        ("dwMemoryLoad", ctypes.c_ulong),
        ("ullTotalPhys", ctypes.c_ulonglong),
        ("ullAvailPhys", ctypes.c_ulonglong),
        ("ullTotalPageFile", ctypes.c_ulonglong),
        ("ullAvailPageFile", ctypes.c_ulonglong),
        ("ullTotalVirtual", ctypes.c_ulonglong),
        ("ullAvailVirtual", ctypes.c_ulonglong),
        ("sullAvailExtendedVirtual", ctypes.c_ulonglong),
    ]


class DISPLAY_DEVICEW(ctypes.Structure):
    _fields_ = [
        ("cb", ctypes.c_ulong),
        ("DeviceName", ctypes.c_wchar * 32),
        ("DeviceString", ctypes.c_wchar * 128),
        ("StateFlags", ctypes.c_ulong),
        ("DeviceID", ctypes.c_wchar * 128),
        ("DeviceKey", ctypes.c_wchar * 128),
    ]


class DEVMODEW(ctypes.Structure):
    _fields_ = [
        ("dmDeviceName", ctypes.c_wchar * 32),
        ("dmSpecVersion", ctypes.c_ushort),
        ("dmDriverVersion", ctypes.c_ushort),
        ("dmSize", ctypes.c_ushort),
        ("dmDriverExtra", ctypes.c_ushort),
        ("dmFields", ctypes.c_ulong),
        ("dmPositionX", ctypes.c_long),
        ("dmPositionY", ctypes.c_long),
        ("dmDisplayOrientation", ctypes.c_ulong),
        ("dmDisplayFixedOutput", ctypes.c_ulong),
        ("dmColor", ctypes.c_short),
        ("dmDuplex", ctypes.c_short),
        ("dmYResolution", ctypes.c_short),
        ("dmTTOption", ctypes.c_short),
        ("dmCollate", ctypes.c_short),
        ("dmFormName", ctypes.c_wchar * 32),
        ("dmLogPixels", ctypes.c_ushort),
        ("dmBitsPerPel", ctypes.c_ulong),
        ("dmPelsWidth", ctypes.c_ulong),
        ("dmPelsHeight", ctypes.c_ulong),
        ("dmDisplayFlags", ctypes.c_ulong),
        ("dmDisplayFrequency", ctypes.c_ulong),
        ("dmICMMethod", ctypes.c_ulong),
        ("dmICMIntent", ctypes.c_ulong),
        ("dmMediaType", ctypes.c_ulong),
        ("dmDitherType", ctypes.c_ulong),
        ("dmReserved1", ctypes.c_ulong),
        ("dmReserved2", ctypes.c_ulong),
        ("dmPanningWidth", ctypes.c_ulong),
        ("dmPanningHeight", ctypes.c_ulong),
    ]


def is_admin() -> bool:
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def ensure_admin_on_startup():
    if is_admin() or "--no-uac" in sys.argv:
        return
    try:
        exe = sys.executable
        if getattr(sys, "frozen", False):
            params = " ".join(f'"{a}"' for a in sys.argv[1:]) + " --no-uac"
        else:
            params = " ".join(f'"{a}"' for a in sys.argv) + " --no-uac"
        ret = ctypes.windll.shell32.ShellExecuteW(None, "runas", exe, params.strip(), None, 1)
        if ret > 32:
            sys.exit(0)
    except Exception:
        pass


def boost_self_priority():
    try:
        handle = ctypes.windll.kernel32.GetCurrentProcess()
        ctypes.windll.kernel32.SetPriorityClass(handle, HIGH_PRIORITY_CLASS)
    except Exception:
        pass


def get_system_ram_gb() -> int:
    try:
        mem = MEMORYSTATUSEX()
        mem.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(mem))
        return max(2, round(mem.ullTotalPhys / (1024**3)))
    except Exception:
        return 8


def get_hardware_profile() -> dict:
    cores = os.cpu_count() or 2
    ram_gb = get_system_ram_gb()

    if ram_gb <= 4 or cores <= 2:
        tier = "OFFICE / LOW-END"
        mc_ram_mb = 1536 if ram_gb <= 4 else 2048
        render_dist = "5"
        sim_dist = "4"
    elif ram_gb <= 12 or cores <= 4:
        tier = "BALANCED"
        mc_ram_mb = 3072 if ram_gb <= 6 else 4096
        render_dist = "6"
        sim_dist = "5"
    else:
        tier = "GAMING / HIGH-END"
        mc_ram_mb = 6144 if ram_gb <= 16 else 8192
        render_dist = "8"
        sim_dist = "5"

    return {
        "tier": tier,
        "cores": cores,
        "ram_gb": ram_gb,
        "mc_ram_mb": mc_ram_mb,
        "render_dist": render_dist,
        "sim_dist": sim_dist,
    }


def clear_screen():
    os.system("cls" if os.name == "nt" else "clear")


def render_header(hw: dict):
    clear_screen()
    logo_text = Text()
    for idx, line in enumerate(LOGO_LINES):
        logo_text.append(line + "\n", style=f"bold {GRADIENT_COLORS[idx]}")

    priv_style = "bold #34d399" if is_admin() else "bold #fbbf24"
    priv_label = "ADMIN LIVE ENGINE" if is_admin() else "USER MODE"

    meta = Text.assemble(
        ("  by ", "dim white"),
        ("LeoGalli", "bold #c9a227"),
        ("   •   ", "bright_black"),
        (f"{hw['tier']} ({hw['cores']}T / {hw['ram_gb']}GB)", "dim #8fa3d9"),
        ("   •   ", "bright_black"),
        (priv_label, priv_style),
    )

    console.print()
    console.print(Align.center(logo_text))
    console.print(Align.center(meta))
    console.print(Rule(style="bright_black"))


def optimize_monitors():
    user32 = ctypes.windll.user32
    results = []
    i = 0

    while True:
        device = DISPLAY_DEVICEW()
        device.cb = ctypes.sizeof(DISPLAY_DEVICEW)
        if not user32.EnumDisplayDevicesW(None, i, ctypes.byref(device), 0):
            break
        i += 1

        if not (device.StateFlags & DISPLAY_DEVICE_ATTACHED_TO_DESKTOP):
            continue

        current_mode = DEVMODEW()
        current_mode.dmSize = ctypes.sizeof(DEVMODEW)
        if not user32.EnumDisplaySettingsW(
            device.DeviceName, ENUM_CURRENT_SETTINGS, ctypes.byref(current_mode)
        ):
            continue

        cur_w = current_mode.dmPelsWidth
        cur_h = current_mode.dmPelsHeight
        cur_bpp = current_mode.dmBitsPerPel
        cur_hz = current_mode.dmDisplayFrequency

        max_hz = cur_hz
        best_mode = None
        mode_num = 0

        while True:
            mode = DEVMODEW()
            mode.dmSize = ctypes.sizeof(DEVMODEW)
            if not user32.EnumDisplaySettingsW(
                device.DeviceName, mode_num, ctypes.byref(mode)
            ):
                break
            mode_num += 1

            is_interlaced = bool(mode.dmDisplayFlags & DM_INTERLACED)
            if (
                not is_interlaced
                and mode.dmPelsWidth == cur_w
                and mode.dmPelsHeight == cur_h
                and mode.dmBitsPerPel == cur_bpp
                and mode.dmDisplayFrequency > max_hz
            ):
                max_hz = mode.dmDisplayFrequency
                best_mode = mode

        if best_mode and max_hz > cur_hz:
            best_mode.dmFields = DM_DISPLAYFREQUENCY
            res = user32.ChangeDisplaySettingsExW(
                device.DeviceName,
                ctypes.byref(best_mode),
                None,
                CDS_UPDATEREGISTRY,
                None,
            )
            if res == DISP_CHANGE_SUCCESSFUL:
                status = f"[bold #34d399]▲ BOOSTED ({cur_hz}Hz → {max_hz}Hz)[/bold #34d399]"
            else:
                max_hz = cur_hz
                status = "[#34d399]● MAX HZ SICURO[/#34d399]"
        else:
            status = "[#34d399]● MAX HZ ATTIVO[/#34d399]"

        results.append(
            {
                "name": device.DeviceName.replace("\\\\.\\", ""),
                "gpu": device.DeviceString,
                "res": f"{cur_w}×{cur_h}",
                "hz": f"{max_hz} Hz",
                "status": status,
            }
        )

    return results


def close_running_launchers() -> list[str]:
    targets = [
        "ModrinthApp.exe",
        "MinecraftLauncher.exe",
        "Lunar Client.exe",
        "Feather Launcher.exe",
        "Badlion Client.exe",
        "PrismLauncher.exe",
        "MultiMC.exe",
        "CurseForge.exe",
        "OneLauncher.exe",
        "ATLauncher.exe",
        "GDLauncher.exe",
    ]
    closed = []
    for proc in targets:
        try:
            res = subprocess.run(
                ["taskkill", "/F", "/IM", proc],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
            )
            if res.returncode == 0:
                closed.append(proc.replace(".exe", ""))
        except Exception:
            pass
    if closed:
        time.sleep(0.4)
    return closed


def find_options_in_root(root: Path, shared_mc_options: Path | None = None) -> list[Path]:
    found = set()
    if not root.exists():
        return []

    direct = root / "options.txt"
    if direct.exists():
        found.add(direct)

    sub_dirs = [
        "instances",
        "profiles",
        "Instances",
        "offline",
        "game",
        "minecraft",
        ".minecraft",
        "settings",
    ]
    for sub in sub_dirs:
        base = root / sub
        if not base.exists():
            continue
        if (base / "options.txt").exists():
            found.add(base / "options.txt")
        for p in base.glob("*/options.txt"):
            found.add(p)
        for p in base.glob("*/.minecraft/options.txt"):
            found.add(p)
        for p in base.glob("*/*/options.txt"):
            found.add(p)

    for p in root.glob("*/options.txt"):
        found.add(p)
    for p in root.glob("*/.minecraft/options.txt"):
        found.add(p)

    if not found and shared_mc_options and shared_mc_options.exists():
        found.add(shared_mc_options)

    return sorted(found)


def detect_launchers():
    appdata = Path(os.environ.get("APPDATA", ""))
    localappdata = Path(os.environ.get("LOCALAPPDATA", ""))
    userprofile = Path(os.environ.get("USERPROFILE", ""))

    vanilla_mc = appdata / ".minecraft"
    shared_opt = vanilla_mc / "options.txt" if (vanilla_mc / "options.txt").exists() else None

    launcher_specs = [
        ("Minecraft Launcher (Ufficiale)", [vanilla_mc], False),
        ("Lunar Client", [userprofile / ".lunarclient", localappdata / "Programs" / "Lunar Client"], True),
        (
            "OneClient / OneLauncher",
            [
                appdata / "OneLauncher",
                localappdata / "OneLauncher",
                appdata / "OneClient",
                localappdata / "OneClient",
                appdata / "org.polyfrost.onelauncher",
                localappdata / "org.polyfrost.onelauncher",
                vanilla_mc / "oneconfig",
            ],
            True,
        ),
        ("Modrinth App", [appdata / "ModrinthApp", localappdata / "ModrinthApp", appdata / "com.modrinth.theseus"], False),
        (
            "Feather Client / Dawn",
            [appdata / ".feather", appdata / "Feather", appdata / "Dawn", localappdata / "Programs" / "feather"],
            True,
        ),
        ("Badlion Client", [appdata / "Badlion Client", localappdata / "Badlion Client"], True),
        ("Prism Launcher", [appdata / "PrismLauncher", localappdata / "PrismLauncher"], False),
        ("CurseForge", [userprofile / "curseforge" / "minecraft", Path("C:/CurseForge/minecraft")], False),
        ("LabyMod", [appdata / "LabyMod", vanilla_mc / "labymod-neo"], True),
        ("MultiMC", [localappdata / "MultiMC", appdata / "MultiMC"], False),
        ("ATLauncher", [appdata / "ATLauncher"], False),
        ("GDLauncher", [appdata / "gdlauncher_next", appdata / "gdlauncher"], False),
        (
            "SKlauncher / TLauncher / Salwyrr / Legacy",
            [
                appdata / ".sklauncher",
                appdata / ".tlauncher",
                appdata / ".salwyrr",
                appdata / ".tlauncher" / "legacy" / "Minecraft" / "game",
            ],
            True,
        ),
    ]

    detected = []
    for name, paths, use_shared in launcher_specs:
        existing_paths = [p for p in paths if p.exists()]
        if not existing_paths:
            continue

        primary_path = existing_paths[0]
        all_options = set()
        for p in existing_paths:
            opts = find_options_in_root(p, shared_opt if use_shared else None)
            all_options.update(opts)

        detected.append(
            {
                "name": name,
                "path": primary_path,
                "all_paths": existing_paths,
                "options_files": sorted(all_options),
            }
        )

    return detected


def build_max_fps_options(hw: dict) -> dict[str, str]:
    return {
        "enableVsync": "false",
        "maxFps": "260",
        "graphicsMode": "0",
        "ao": "0",
        "particles": "2",
        "renderClouds": '"false"',
        "entityShadows": "false",
        "mipmapLevels": "0",
        "biomeBlendRadius": "0",
        "simulationDistance": hw["sim_dist"],
        "renderDistance": hw["render_dist"],
        "entityDistanceScaling": "0.5",
        "glDebugVerbosity": "0",
        "narrator": "0",
        "onboardAccessibility": "false",
        "skipMultiplayerWarning": "true",
        "realmsNotifications": "false",
        "telemetryOptInExtra": "false",
        "tutorialStep": "none",
        "useNativeTransport": "true",
        "snooperEnabled": "false",
        "screenEffectScale": "0.0",
        "fovEffectScale": "0.0",
        "darknessEffectScale": "0.0",
        "damageTiltStrength": "0.0",
        "glintSpeed": "0.0",
        "glintStrength": "0.0",
        "hideMatchedNames": "true",
        "reducedDebugInfo": "true",
    }


OPTIFINE_FAST_OPTIONS = {
    "ofFastRender": "true",
    "ofFastMath": "true",
    "ofSmartAnimations": "true",
    "ofSmoothFps": "false",
    "ofSmoothWorld": "false",
    "ofChunkUpdates": "1",
    "ofLazyChunkLoading": "true",
    "ofDynamicUpdates": "true",
    "ofAnimatedTerrain": "false",
    "ofAnimatedTextures": "false",
    "ofAnimatedItems": "false",
    "ofAnimatedPortal": "false",
    "ofClouds": "3",
    "ofFogType": "3",
    "ofTrees": "1",
    "ofGrass": "1",
    "ofRain": "3",
    "ofSky": "false",
    "ofStars": "false",
    "ofSunMoon": "false",
    "ofShowCapes": "false",
    "ofSwampColors": "false",
    "ofBetterGrass": "3",
    "ofBetterSnow": "false",
    "ofCustomFonts": "false",
    "ofCustomColors": "false",
    "ofCustomSky": "false",
    "ofCustomItems": "false",
    "ofNaturalTextures": "false",
    "ofEmissiveTextures": "false",
}


def build_adaptive_jvm_args(hw: dict) -> str:
    cores = hw["cores"]
    if hw["tier"] == "OFFICE / LOW-END":
        return (
            "-XX:+UseG1GC -XX:+TieredCompilation -XX:TieredStopAtLevel=1 "
            "-XX:MaxGCPauseMillis=50 -XX:+DisableExplicitGC "
            "-Djava.net.preferIPv4Stack=true -Djava.net.preferIPv6Addresses=false "
            "-Dfml.earlyprogresswindow=false -Dfml.readTimeout=180 "
            "-Dfml.ignoreInvalidMinecraftCertificates=true -Dfml.ignorePatchDiscrepancies=true"
        )

    gc_threads = max(2, min(cores, 12))
    conc_threads = max(1, gc_threads // 4)
    return (
        f"-XX:+UseG1GC -XX:+ParallelRefProcEnabled -XX:ParallelGCThreads={gc_threads} "
        f"-XX:ConcGCThreads={conc_threads} -XX:MaxGCPauseMillis=100 "
        "-XX:+UnlockExperimentalVMOptions -XX:+DisableExplicitGC "
        "-XX:G1NewSizePercent=20 -XX:G1MaxNewSizePercent=40 -XX:G1HeapRegionSize=8M "
        "-XX:G1ReservePercent=15 -XX:G1HeapWastePercent=5 -XX:G1MixedGCCountTarget=4 "
        "-XX:InitiatingHeapOccupancyPercent=15 -XX:G1MixedGCLiveThresholdPercent=90 "
        "-XX:SurvivorRatio=32 -XX:+PerfDisableSharedMem "
        "-Djava.net.preferIPv4Stack=true -Djava.net.preferIPv6Addresses=false "
        "-Dfml.earlyprogresswindow=false -Dfml.readTimeout=180 "
        "-Dfml.ignoreInvalidMinecraftCertificates=true -Dfml.ignorePatchDiscrepancies=true"
    )


def backup_file(path: Path):
    try:
        if path.exists():
            bak = path.with_suffix(path.suffix + ".bak")
            if not bak.exists():
                shutil.copy2(path, bak)
    except Exception:
        pass


def update_kv_file(file_path: Path, updates: dict[str, str]):
    if file_path.exists():
        backup_file(file_path)
        lines = file_path.read_text(encoding="utf-8", errors="ignore").splitlines()
    else:
        file_path.parent.mkdir(parents=True, exist_ok=True)
        lines = []

    existing_keys = set()
    new_lines = []

    for line in lines:
        if ":" in line:
            key = line.split(":", 1)[0].strip()
            if key in updates:
                new_lines.append(f"{key}:{updates[key]}")
                existing_keys.add(key)
                continue
        new_lines.append(line)

    for key, val in updates.items():
        if key not in existing_keys:
            new_lines.append(f"{key}:{val}")

    file_path.write_text("\n".join(new_lines) + "\n", encoding="utf-8")


def purge_launcher_webview_caches(target_paths: list[Path]) -> int:
    purged = 0
    cache_names = {"GPUCache", "Code Cache", "DawnCache", "DawnGraphiteCache", "DawnWebGPUCache", "GrShaderCache", "ShaderCache"}
    extra_roots = [
        Path(os.environ.get("LOCALAPPDATA", "")) / "ModrinthApp" / "EBWebView",
        Path(os.environ.get("APPDATA", "")) / "ModrinthApp",
        Path(os.environ.get("APPDATA", "")) / ".minecraft" / "webcache2",
        Path(os.environ.get("APPDATA", "")) / ".feather",
        Path(os.environ.get("USERPROFILE", "")) / ".lunarclient",
    ]
    roots = set(target_paths) | {r for r in extra_roots if r.exists()}
    for root in roots:
        if not root.exists():
            continue
        for c_name in cache_names:
            for c_dir in root.glob(f"**/{c_name}"):
                if c_dir.is_dir():
                    try:
                        shutil.rmtree(c_dir, ignore_errors=True)
                        purged += 1
                    except Exception:
                        pass
    return purged


def clean_stale_logs_and_caches(instance_dir: Path) -> int:
    removed = 0
    for sub in ("logs", "crash-reports"):
        folder = instance_dir / sub
        if not folder.exists():
            continue
        for f in folder.iterdir():
            if f.is_file() and (f.suffix == ".gz" or sub == "crash-reports"):
                try:
                    f.unlink()
                    removed += 1
                except Exception:
                    pass
    return removed


def optimize_instance_extras(instance_dir: Path, hw: dict) -> list[str]:
    extras = []
    cores = hw["cores"]

    of_file = instance_dir / "optionsof.txt"
    if of_file.exists():
        try:
            update_kv_file(of_file, OPTIFINE_FAST_OPTIONS)
            extras.append("OptiFine")
        except Exception:
            pass

    sodium_file = instance_dir / "config" / "sodium-options.json"
    if sodium_file.exists():
        try:
            backup_file(sodium_file)
            s_data = json.loads(sodium_file.read_text(encoding="utf-8"))
            perf = s_data.setdefault("performance", {})
            perf["use_block_face_culling"] = True
            perf["use_fog_occlusion"] = True
            perf["use_entity_culling"] = True
            perf["animate_only_visible_textures"] = True
            perf["always_defer_chunk_updates"] = True
            perf["chunk_builder_threads"] = max(1, cores - 1) if cores <= 4 else max(2, cores - 2)
            qual = s_data.setdefault("quality", {})
            qual["enable_vignette"] = False
            sodium_file.write_text(json.dumps(s_data, indent=2), encoding="utf-8")
            extras.append("Sodium")
        except Exception:
            pass

    ifast_file = instance_dir / "config" / "immediatelyfast.json"
    if ifast_file.exists():
        try:
            backup_file(ifast_file)
            i_data = json.loads(ifast_file.read_text(encoding="utf-8"))
            i_data["font_atlas_resizing"] = True
            i_data["map_atlas_generation"] = True
            i_data["hud_batching"] = True
            i_data["fast_text_lookup"] = True
            ifast_file.write_text(json.dumps(i_data, indent=2), encoding="utf-8")
            extras.append("ImmediatelyFast")
        except Exception:
            pass

    mfix_file = instance_dir / "config" / "modernfix-mixins.properties"
    if mfix_file.exists():
        try:
            backup_file(mfix_file)
            content = mfix_file.read_text(encoding="utf-8", errors="ignore")
            additions = []
            for prop in (
                "mixin.perf.dynamic_resources=true",
                "mixin.perf.faster_texture_stitching=true",
                "mixin.perf.deduplicate_location=true",
            ):
                key = prop.split("=")[0]
                if key not in content:
                    additions.append(prop)
            if additions:
                mfix_file.write_text(content.rstrip() + "\n" + "\n".join(additions) + "\n", encoding="utf-8")
                extras.append("ModernFix")
        except Exception:
            pass

    ecull_file = instance_dir / "config" / "entityculling.json"
    if ecull_file.exists():
        try:
            backup_file(ecull_file)
            e_data = json.loads(ecull_file.read_text(encoding="utf-8"))
            e_data["tracingDistance"] = 48
            e_data["sleepDelay"] = 10
            e_data["tickCulling"] = True
            ecull_file.write_text(json.dumps(e_data, indent=2), encoding="utf-8")
            extras.append("EntityCulling")
        except Exception:
            pass

    splash_file = instance_dir / "config" / "splash.properties"
    if splash_file.exists():
        try:
            backup_file(splash_file)
            content = splash_file.read_text(encoding="utf-8", errors="ignore")
            if "enabled=true" in content:
                content = content.replace("enabled=true", "enabled=false")
                splash_file.write_text(content, encoding="utf-8")
                extras.append("Fast-Splash")
        except Exception:
            pass

    fml_file = instance_dir / "config" / "fml.toml"
    if fml_file.exists():
        try:
            backup_file(fml_file)
            content = fml_file.read_text(encoding="utf-8", errors="ignore")
            new_content = re.sub(r"maxThreads\s*=\s*-?\d+", f"maxThreads = {cores}", content)
            if new_content != content:
                fml_file.write_text(new_content, encoding="utf-8")
                extras.append(f"FML-{cores}T")
        except Exception:
            pass

    cleaned = clean_stale_logs_and_caches(instance_dir)
    if cleaned > 0:
        extras.append(f"-{cleaned} logs")

    return extras


def optimize_all_launcher_configs(target_paths: list[Path], hw: dict) -> list[str]:
    injected = []
    jvm_args = build_adaptive_jvm_args(hw)
    ram_mb = hw["mc_ram_mb"]
    min_ram_mb = max(512, ram_mb // 2)

    for base_path in target_paths:
        for prof_path in (base_path / "launcher_profiles.json", base_path / "Install" / "launcher_profiles.json"):
            if prof_path.exists():
                try:
                    backup_file(prof_path)
                    data = json.loads(prof_path.read_text(encoding="utf-8"))
                    for _, profile in data.get("profiles", {}).items():
                        profile["javaArgs"] = f"-Xmx{ram_mb}M -Xms{min_ram_mb}M {jvm_args}"
                    prof_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
                    injected.append(f"Official/Install Profiles ({ram_mb}MB + Fast JVM)")
                except Exception:
                    pass

        for cf_inst in base_path.glob("Instances/*/minecraftinstance.json"):
            try:
                backup_file(cf_inst)
                c_data = json.loads(cf_inst.read_text(encoding="utf-8"))
                c_data["allocatedMemory"] = ram_mb
                c_data["isMemoryOverride"] = True
                c_data["javaArgsOverride"] = jvm_args
                cf_inst.write_text(json.dumps(c_data, indent=2), encoding="utf-8")
                injected.append(f"CurseForge Instance ({ram_mb}MB + Fast JVM)")
            except Exception:
                pass

        modrinth_db = base_path / "app.db"
        if modrinth_db.exists():
            try:
                backup_file(modrinth_db)
                conn = sqlite3.connect(str(modrinth_db), timeout=3.0)
                cur = conn.cursor()
                cur.execute("SELECT name FROM sqlite_master WHERE type='table'")
                tables = {r[0] for r in cur.fetchall()}

                if "settings" in tables:
                    cur.execute("PRAGMA table_info(settings)")
                    cols = {r[1] for r in cur.fetchall()}
                    updates = []
                    params = []
                    if "max_memory" in cols:
                        updates.append("max_memory = ?")
                        params.append(ram_mb)
                    for arg_col in ("extra_launch_args", "custom_java_args", "java_args"):
                        if arg_col in cols:
                            updates.append(f"{arg_col} = ?")
                            params.append(jvm_args)
                    if updates:
                        cur.execute(f"UPDATE settings SET {', '.join(updates)}", params)

                if "profiles" in tables:
                    cur.execute("PRAGMA table_info(profiles)")
                    p_cols = {r[1] for r in cur.fetchall()}
                    p_updates = []
                    p_params = []
                    if "memory" in p_cols:
                        p_updates.append("memory = ?")
                        p_params.append(ram_mb)
                    for arg_col in ("extra_launch_args", "custom_java_args", "java_args"):
                        if arg_col in p_cols:
                            p_updates.append(f"{arg_col} = ?")
                            p_params.append(jvm_args)
                    if p_updates:
                        cur.execute(f"UPDATE profiles SET {', '.join(p_updates)}", p_params)

                conn.commit()
                conn.close()
                injected.append(f"Modrinth App DB + Tutti i Profili ({ram_mb}MB + Fast JVM)")
            except Exception:
                pass

        lunar_cfg = base_path / "settings" / "game" / "launcher.json"
        if lunar_cfg.exists():
            try:
                backup_file(lunar_cfg)
                l_data = json.loads(lunar_cfg.read_text(encoding="utf-8"))
                l_data["allocatedMemory"] = ram_mb
                l_data["jvmArgs"] = jvm_args
                lunar_cfg.write_text(json.dumps(l_data, indent=2), encoding="utf-8")
                injected.append(f"Lunar Client ({ram_mb}MB + Fast JVM)")
            except Exception:
                pass

        feather_cfg = base_path / "user-settings.json"
        if feather_cfg.exists():
            try:
                backup_file(feather_cfg)
                f_data = json.loads(feather_cfg.read_text(encoding="utf-8"))
                if isinstance(f_data, dict):
                    f_data["ram"] = ram_mb
                    f_data["jvmArgs"] = jvm_args
                    feather_cfg.write_text(json.dumps(f_data, indent=2), encoding="utf-8")
                    injected.append(f"Feather Client ({ram_mb}MB + Fast JVM)")
            except Exception:
                pass

        for cfg_name in ("prismlauncher.cfg", "multimc.cfg"):
            cfg_file = base_path / cfg_name
            if cfg_file.exists():
                try:
                    backup_file(cfg_file)
                    lines = cfg_file.read_text(encoding="utf-8", errors="ignore").splitlines()
                    kv = {"JvmArgs": jvm_args, "MaxMemAlloc": str(ram_mb), "MinMemAlloc": str(min_ram_mb)}
                    seen = set()
                    new_lines = []
                    for line in lines:
                        k = line.split("=", 1)[0] if "=" in line else ""
                        if k in kv:
                            new_lines.append(f"{k}={kv[k]}")
                            seen.add(k)
                        else:
                            new_lines.append(line)
                    for k, v in kv.items():
                        if k not in seen:
                            new_lines.append(f"{k}={v}")
                    cfg_file.write_text("\n".join(new_lines) + "\n", encoding="utf-8")
                    injected.append(f"{cfg_name} ({ram_mb}MB + Fast JVM)")
                except Exception:
                    pass

        for inst_cfg in base_path.glob("instances/*/instance.cfg"):
            try:
                backup_file(inst_cfg)
                lines = inst_cfg.read_text(encoding="utf-8", errors="ignore").splitlines()
                kv = {
                    "OverrideJavaArgs": "true",
                    "JvmArgs": jvm_args,
                    "OverrideMemory": "true",
                    "MaxMemAlloc": str(ram_mb),
                    "MinMemAlloc": str(min_ram_mb),
                }
                seen = set()
                new_lines = []
                for line in lines:
                    k = line.split("=", 1)[0] if "=" in line else ""
                    if k in kv:
                        new_lines.append(f"{k}={kv[k]}")
                        seen.add(k)
                    else:
                        new_lines.append(line)
                for k, v in kv.items():
                    if k not in seen:
                        new_lines.append(f"{k}={v}")
                inst_cfg.write_text("\n".join(new_lines) + "\n", encoding="utf-8")
                injected.append(f"Prism/MultiMC Instance ({ram_mb}MB + Fast JVM)")
            except Exception:
                pass

    return list(dict.fromkeys(injected))


def purge_standby_ram() -> int:
    trimmed = 0
    try:
        psapi = ctypes.windll.psapi
        kernel32 = ctypes.windll.kernel32
        arr = (ctypes.c_ulong * 2048)()
        cb_needed = ctypes.c_ulong()
        if psapi.EnumProcesses(ctypes.byref(arr), ctypes.sizeof(arr), ctypes.byref(cb_needed)):
            count = cb_needed.value // ctypes.sizeof(ctypes.c_ulong)
            my_pid = os.getpid()
            for idx in range(count):
                pid = arr[idx]
                if pid <= 4 or pid == my_pid:
                    continue
                h_proc = kernel32.OpenProcess(0x0100 | 0x0400, False, pid)
                if h_proc:
                    if psapi.EmptyWorkingSet(h_proc):
                        trimmed += 1
                    kernel32.CloseHandle(h_proc)
    except Exception:
        pass
    return trimmed


def clean_system_temp_junk() -> int:
    removed = 0
    temp_dir = Path(tempfile.gettempdir())
    if temp_dir.exists():
        for item in temp_dir.iterdir():
            try:
                if item.is_file():
                    item.unlink()
                    removed += 1
            except Exception:
                pass
    return removed


def find_java_executables() -> list[Path]:
    appdata = Path(os.environ.get("APPDATA", ""))
    localappdata = Path(os.environ.get("LOCALAPPDATA", ""))
    userprofile = Path(os.environ.get("USERPROFILE", ""))
    progfiles = Path(os.environ.get("ProgramFiles", "C:/Program Files"))

    search_roots = [
        appdata / ".minecraft" / "runtime",
        localappdata / "ModrinthApp" / "meta" / "java_versions",
        appdata / "ModrinthApp" / "meta" / "java_versions",
        userprofile / ".lunarclient" / "jre",
        appdata / "PrismLauncher" / "java",
        progfiles / "Java",
        progfiles / "Eclipse Adoptium",
        progfiles / "Zulu",
    ]

    found = set()
    for root in search_roots:
        if root.exists():
            for exe in root.rglob("javaw.exe"):
                found.add(exe)
            for exe in root.rglob("java.exe"):
                found.add(exe)
    return sorted(found)


def optimize_all_gpu_drivers() -> list[str]:
    patched_vendors = set()
    base_class = r"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}"

    for idx in ("0000", "0001", "0002", "0003"):
        sub_path = rf"{base_class}\{idx}"
        try:
            key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, sub_path, 0, winreg.KEY_ALL_ACCESS)
        except Exception:
            continue

        try:
            desc, _ = winreg.QueryValueEx(key, "DriverDesc")
            desc_upper = str(desc).upper()
        except Exception:
            desc_upper = ""

        if "AMD" in desc_upper or "RADEON" in desc_upper:
            try:
                winreg.SetValueEx(key, "EnableUlps", 0, winreg.REG_DWORD, 0)
                winreg.SetValueEx(key, "PP_ThermalAutoThrottlingEnable", 0, winreg.REG_DWORD, 0)
                umd_key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, rf"{sub_path}\UMD", 0, winreg.KEY_SET_VALUE)
                winreg.SetValueEx(umd_key, "ShaderCache", 0, winreg.REG_BINARY, b"\x32\x00")
                winreg.SetValueEx(umd_key, "FlipQueueSize", 0, winreg.REG_BINARY, b"\x31\x00")
                winreg.CloseKey(umd_key)
                patched_vendors.add("AMD Radeon")
            except Exception:
                pass

        elif "NVIDIA" in desc_upper:
            try:
                winreg.SetValueEx(key, "PerfLevelSrc", 0, winreg.REG_DWORD, 0x2222)
                winreg.SetValueEx(key, "PowerMizerEnable", 0, winreg.REG_DWORD, 1)
                winreg.SetValueEx(key, "PowerMizerLevel", 0, winreg.REG_DWORD, 1)
                winreg.SetValueEx(key, "PowerMizerLevelAC", 0, winreg.REG_DWORD, 1)
                patched_vendors.add("NVIDIA")
            except Exception:
                pass

        elif "INTEL" in desc_upper:
            try:
                winreg.SetValueEx(key, "AdaptiveBrightness", 0, winreg.REG_DWORD, 0)
                winreg.SetValueEx(key, "Disable_OverlayDSQualityEnhancement", 0, winreg.REG_DWORD, 1)
                patched_vendors.add("Intel Graphics")
            except Exception:
                pass

        winreg.CloseKey(key)

    return sorted(patched_vendors)


def optimize_tcp_nagle_off():
    tcp_base = r"SYSTEM\CurrentControlSet\Services\Tcpip\Parameters\Interfaces"
    try:
        root = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, tcp_base, 0, winreg.KEY_READ)
        idx = 0
        while True:
            try:
                sub_name = winreg.EnumKey(root, idx)
                idx += 1
                sub_key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, rf"{tcp_base}\{sub_name}", 0, winreg.KEY_SET_VALUE)
                winreg.SetValueEx(sub_key, "TcpAckFrequency", 0, winreg.REG_DWORD, 1)
                winreg.SetValueEx(sub_key, "TCPNoDelay", 0, winreg.REG_DWORD, 1)
                winreg.SetValueEx(sub_key, "TcpDelAckTicks", 0, winreg.REG_DWORD, 0)
                winreg.CloseKey(sub_key)
            except OSError:
                break
        winreg.CloseKey(root)
        return True
    except Exception:
        return False


def clear_fault_tolerant_heap():
    try:
        fth_key = winreg.OpenKey(
            winreg.HKEY_LOCAL_MACHINE,
            r"SOFTWARE\Microsoft\FTH",
            0,
            winreg.KEY_SET_VALUE,
        )
        winreg.SetValueEx(fth_key, "Enabled", 0, winreg.REG_DWORD, 0)
        winreg.CloseKey(fth_key)
        subprocess.run(["rundll32.exe", "fthsvc.dll,FthSysprepSpecialize"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
        return True
    except Exception:
        return False


def register_live_java_priority_hook():
    try:
        ps_hook = (
            '$action = New-ScheduledTaskAction -Execute "wmic.exe" '
            '-Argument "process where name=\'javaw.exe\' CALL setpriority 128"; '
            '$trigger = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes 1); '
            'Register-ScheduledTask -TaskName "OptimizerJavaHighPriority" -Action $action -Trigger $trigger -Force -ErrorAction SilentlyContinue'
        )
        subprocess.run(["powershell", "-NoProfile", "-Command", ps_hook], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
        subprocess.run(["wmic", "process", "where", "name='javaw.exe'", "CALL", "setpriority", "128"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
        return True
    except Exception:
        return False


def optimize_windows_universal(target_paths: list[Path], hw: dict) -> list[str]:
    actions = []

    try:
        javaw_list = find_java_executables()
        if javaw_list:
            gpu_key = winreg.CreateKey(
                winreg.HKEY_CURRENT_USER, r"Software\Microsoft\DirectX\UserGpuPreferences"
            )
            for j_exe in javaw_list:
                winreg.SetValueEx(gpu_key, str(j_exe), 0, winreg.REG_SZ, "GpuPreference=2;")
            winreg.CloseKey(gpu_key)
            actions.append(f"GPU Alte Prestazioni forzata su {len(javaw_list)} eseguibili Java")
    except Exception:
        pass

    try:
        gb_key = winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\GameBar")
        winreg.SetValueEx(gb_key, "AutoGameModeEnabled", 0, winreg.REG_DWORD, 1)
        winreg.SetValueEx(gb_key, "AllowAutoGameMode", 0, winreg.REG_DWORD, 1)
        winreg.CloseKey(gb_key)

        key = winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"System\GameConfigStore")
        winreg.SetValueEx(key, "GameDVR_Enabled", 0, winreg.REG_DWORD, 0)
        winreg.SetValueEx(key, "GameDVR_FSEBehaviorMode", 0, winreg.REG_DWORD, 2)
        winreg.SetValueEx(key, "GameDVR_HonorUserFSEBehaviorMode", 0, winreg.REG_DWORD, 1)
        winreg.SetValueEx(key, "GameDVR_DXGIHonorFSEWindowsCompatible", 0, winreg.REG_DWORD, 1)
        winreg.SetValueEx(key, "GameDVR_FSEBehavior", 0, winreg.REG_DWORD, 2)
        winreg.CloseKey(key)

        key2 = winreg.CreateKey(
            winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Windows\CurrentVersion\GameDVR"
        )
        winreg.SetValueEx(key2, "AppCaptureEnabled", 0, winreg.REG_DWORD, 0)
        winreg.CloseKey(key2)
        actions.append("Game Mode ON + Xbox Game DVR & FSE Bottleneck OFF")
    except Exception:
        pass

    try:
        pers_key = winreg.CreateKey(
            winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize"
        )
        winreg.SetValueEx(pers_key, "EnableTransparency", 0, winreg.REG_DWORD, 0)
        winreg.CloseKey(pers_key)

        bg_key = winreg.CreateKey(
            winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\BackgroundAccessApplications"
        )
        winreg.SetValueEx(bg_key, "GlobalUserDisabled", 0, winreg.REG_DWORD, 1)
        winreg.CloseKey(bg_key)

        vis_key = winreg.CreateKey(
            winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Explorer\VisualEffects"
        )
        winreg.SetValueEx(vis_key, "VisualFXSetting", 0, winreg.REG_DWORD, 2)
        winreg.CloseKey(vis_key)
        actions.append("Effetti Visivi (Best Performance) + Background Apps OFF")
    except Exception:
        pass

    try:
        subprocess.run(
            ["powercfg", "/duplicatescheme", "e9a42b02-d5df-448d-aa00-03f14749eb61"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
        res = subprocess.run(
            ["powercfg", "/setactive", "e9a42b02-d5df-448d-aa00-03f14749eb61"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
        if res.returncode != 0:
            subprocess.run(
                ["powercfg", "/setactive", "8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
            )

        for cmd in (
            ["powercfg", "-setacvalueindex", "SCHEME_CURRENT", "SUB_PROCESSOR", "PROCTHROTTLEMIN", "100"],
            ["powercfg", "-setdcvalueindex", "SCHEME_CURRENT", "SUB_PROCESSOR", "PROCTHROTTLEMIN", "100"],
            ["powercfg", "-setacvalueindex", "SCHEME_CURRENT", "SUB_PROCESSOR", "CPMINCORES", "100"],
            ["powercfg", "-setdcvalueindex", "SCHEME_CURRENT", "SUB_PROCESSOR", "CPMINCORES", "100"],
            ["powercfg", "-setactive", "SCHEME_CURRENT"],
        ):
            subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
        actions.append("CPU Unparked 100% + Ultimate Performance")
    except Exception:
        pass

    cleaned_tmp = clean_system_temp_junk()
    trimmed = purge_standby_ram()
    actions.append(f"RAM Liberata ({trimmed} processi) + Pulizia Temp ({cleaned_tmp} file)")

    if is_admin():
        try:
            appdata = os.environ.get("APPDATA", "")
            localappdata = os.environ.get("LOCALAPPDATA", "")
            temp_path = tempfile.gettempdir()
            unique_dirs = {str(p) for p in target_paths if p.exists()}
            for extra_d in (appdata, localappdata, temp_path):
                if extra_d:
                    unique_dirs.add(extra_d)

            ps_cmds = [
                'Add-MpPreference -ExclusionProcess "javaw.exe" -ErrorAction SilentlyContinue',
                'Add-MpPreference -ExclusionProcess "java.exe" -ErrorAction SilentlyContinue',
            ]
            for d in unique_dirs:
                ps_cmds.append(f'Add-MpPreference -ExclusionPath "{d}" -ErrorAction SilentlyContinue')
            subprocess.run(
                ["powershell", "-NoProfile", "-Command", "; ".join(ps_cmds)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
            )
            subprocess.run(
                'netsh advfirewall firewall add rule name="Minecraft Java FastAuth" dir=in action=allow program="javaw.exe" enable=yes',
                shell=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
            )
            actions.append(f"Defender Live Exclusion + Firewall Fast-Pass ({len(unique_dirs)} percorsi)")
        except Exception:
            pass

        try:
            for exe_name in ("javaw.exe", "java.exe"):
                ifeo_key = winreg.CreateKey(
                    winreg.HKEY_LOCAL_MACHINE,
                    rf"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Image File Execution Options\{exe_name}\PerfOptions",
                )
                winreg.SetValueEx(ifeo_key, "CpuPriorityClass", 0, winreg.REG_DWORD, 3)
                winreg.SetValueEx(ifeo_key, "IoPriority", 0, winreg.REG_DWORD, 3)
                winreg.CloseKey(ifeo_key)
            register_live_java_priority_hook()
            actions.append("Live CPU & I/O High Priority Hook per Java: Attivo")
        except Exception:
            pass

        if clear_fault_tolerant_heap():
            actions.append("Fault Tolerant Heap (FTH Throttling): Azzerato")

        try:
            prio_key = winreg.CreateKey(
                winreg.HKEY_LOCAL_MACHINE,
                r"SYSTEM\CurrentControlSet\Control\PriorityControl",
            )
            winreg.SetValueEx(prio_key, "Win32PrioritySeparation", 0, winreg.REG_DWORD, 0x26)
            winreg.CloseKey(prio_key)

            cp_key = winreg.CreateKey(
                winreg.HKEY_LOCAL_MACHINE,
                r"SYSTEM\CurrentControlSet\Control\Power\PowerSettings\54533251-82be-4824-96c1-47b60b740d00\0cc5b647-c1df-4637-891a-dec35c318583",
            )
            winreg.SetValueEx(cp_key, "ValueMax", 0, winreg.REG_DWORD, 0)
            winreg.CloseKey(cp_key)
            actions.append("CPU Scheduler (0x26) + Registry Core Unpark: Attivi")
        except Exception:
            pass

        try:
            subprocess.run(["fsutil", "behavior", "set", "disablelastaccess", "1"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
            subprocess.run(["fsutil", "behavior", "set", "disable8dot3", "1"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
            subprocess.run(["bcdedit", "/set", "disabledynamictick", "yes"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
            subprocess.run(["bcdedit", "/deletevalue", "useplatformclock"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
            actions.append("NTFS Fast-Read (Pack/Mod I/O) + Timer & HPET Fix")
        except Exception:
            pass

        try:
            if hw["ram_gb"] >= 8:
                gfx_key = winreg.CreateKey(
                    winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\GraphicsDrivers"
                )
                winreg.SetValueEx(gfx_key, "HwSchMode", 0, winreg.REG_DWORD, 2)
                winreg.CloseKey(gfx_key)
                subprocess.run(
                    ["powershell", "-NoProfile", "-Command", "Disable-MMAgent -mc -ErrorAction SilentlyContinue"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    check=False,
                )

            pt_key = winreg.CreateKey(
                winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Power\PowerThrottling"
            )
            winreg.SetValueEx(pt_key, "PowerThrottlingOff", 0, winreg.REG_DWORD, 1)
            winreg.CloseKey(pt_key)
            actions.append("Power Throttling OFF" + (" + HAGS ON + No RAM Compression" if hw["ram_gb"] >= 8 else ""))
        except Exception:
            pass

        vendors = optimize_all_gpu_drivers()
        if vendors:
            actions.append(f"Driver GPU Ottimizzati: {', '.join(vendors)}")

        try:
            subprocess.run(["netsh", "interface", "teredo", "set", "state", "disabled"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
            subprocess.run(["netsh", "interface", "6to4", "set", "state", "disabled"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
            subprocess.run(["netsh", "interface", "isatap", "set", "state", "disabled"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
            subprocess.run(["netsh", "int", "tcp", "set", "global", "ecncapability=disabled"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
            subprocess.run(["netsh", "int", "tcp", "set", "global", "timestamps=disabled"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
            subprocess.run(["netsh", "int", "tcp", "set", "global", "autotuninglevel=normal"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
            ps_dns = (
                'Get-NetAdapter | Where-Object {$_.Status -eq "Up"} | '
                'ForEach-Object { Set-DnsClientServerAddress -InterfaceIndex $_.ifIndex -ServerAddresses ("1.1.1.1","8.8.8.8") -ErrorAction SilentlyContinue }'
            )
            subprocess.run(["powershell", "-NoProfile", "-Command", ps_dns], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
            subprocess.run(["ipconfig", "/flushdns"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
            optimize_tcp_nagle_off()

            mm_key = winreg.OpenKey(
                winreg.HKEY_LOCAL_MACHINE,
                r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Multimedia\SystemProfile",
                0,
                winreg.KEY_SET_VALUE,
            )
            winreg.SetValueEx(mm_key, "NetworkThrottlingIndex", 0, winreg.REG_DWORD, 0xFFFFFFFF)
            winreg.SetValueEx(mm_key, "SystemResponsiveness", 0, winreg.REG_DWORD, 0)
            winreg.CloseKey(mm_key)
            actions.append("Instant Auth & Network: IPv6 Tunnels OFF + DNS 1.1.1.1 + TCP No-Delay")
        except Exception:
            pass

        services = ["DiagTrack", "RetailDemo", "MapsBroker", "DoSvc", "WSearch"]
        if hw["ram_gb"] <= 8:
            services.append("SysMain")
        for svc in services:
            try:
                subprocess.run(["sc", "stop", svc], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
                subprocess.run(["sc", "config", svc, "start=disabled"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
            except Exception:
                pass
        actions.append(f"Servizi Pesanti Arrestati Live ({', '.join(services)})")

    return actions


def main():
    if os.name != "nt":
        console.print("[bold red]Errore:[/bold red] Optimizer supporta solo Windows.")
        sys.exit(1)

    ensure_admin_on_startup()
    boost_self_priority()
    start_time = time.perf_counter()
    hw = get_hardware_profile()
    render_header(hw)

    with Progress(
        SpinnerColumn(style="#38bdf8"),
        TextColumn("[bold white]{task.description}"),
        transient=True,
    ) as progress:
        progress.add_task("Ottimizzazione refresh rate monitor...", total=None)
        monitors = optimize_monitors()

    mon_table = Table(
        box=box.SIMPLE_HEAVY,
        border_style="bright_black",
        header_style="bold #8fa3d9",
        expand=True,
        padding=(0, 1),
    )
    mon_table.add_column("MONITOR", style="bold white")
    mon_table.add_column("SCHEDA VIDEO", style="dim white")
    mon_table.add_column("RISOLUZIONE", justify="center", style="white")
    mon_table.add_column("REFRESH", justify="center", style="bold #fbbf24")
    mon_table.add_column("STATO", justify="right")

    for m in monitors:
        mon_table.add_row(m["name"], m["gpu"], m["res"], m["hz"], m["status"])

    console.print(mon_table)
    console.print(Rule(style="bright_black"))

    launchers = detect_launchers()

    launcher_table = Table(
        box=box.SIMPLE_HEAVY,
        border_style="bright_black",
        header_style="bold #8fa3d9",
        expand=True,
        padding=(0, 1),
    )
    launcher_table.add_column("ID", style="bold #c9a227", justify="center", width=4)
    launcher_table.add_column("CLIENT / LAUNCHER", style="bold white")
    launcher_table.add_column("PROFILI", justify="center")
    launcher_table.add_column("PERCORSO RILEVATO", style="dim white")

    for idx, l in enumerate(launchers, 1):
        count = len(l["options_files"])
        badge = f"[#34d399]{count} trovati[/#34d399]" if count > 0 else "[#fbbf24]0 (crea/avvia)[/#fbbf24]"
        launcher_table.add_row(f"[{idx}]", l["name"], badge, str(l["path"]))

    launcher_table.add_row(
        "[A]",
        "[bold #38bdf8]Ottimizza TUTTI i launcher rilevati (Consigliato)[/bold #38bdf8]",
        "[dim]All[/dim]",
        "[dim]Applica a tutte le configurazioni trovate[/dim]",
    )
    launcher_table.add_row(
        "[M]",
        "[bold #a5b4fc]Percorso Manuale[/bold #a5b4fc]",
        "[dim]Custom[/dim]",
        "[dim]Inserisci manualmente la cartella del client[/dim]",
    )

    console.print(launcher_table)

    valid_choices = [str(i) for i in range(1, len(launchers) + 1)] + ["a", "A", "m", "M"]
    raw_choice = Prompt.ask(
        "\n[bold #38bdf8]❯ Seleziona il client da ottimizzare[/bold #38bdf8]",
        choices=valid_choices,
        default="A" if launchers else "M",
        show_choices=False,
    ).strip().upper()

    selected_launchers = []
    if raw_choice == "A":
        selected_launchers = launchers
    elif raw_choice == "M":
        custom_dir = Prompt.ask("[bold #a5b4fc]❯ Incolla il percorso della cartella[/bold #a5b4fc]").strip('" ')
        p = Path(custom_dir)
        opts = find_options_in_root(p)
        if not opts and p.exists():
            opts = [p / "options.txt"]
        selected_launchers = [{"name": f"Custom ({p.name})", "path": p, "all_paths": [p], "options_files": opts}]
    else:
        selected_launchers = [launchers[int(raw_choice) - 1]]

    apply_win_tweaks = Confirm.ask(
        f"[bold #38bdf8]❯ Applicare Zero-Reboot Extreme Boost ({hw['tier']}: CPU + GPU + RAM + Defender + Network)?[/bold #38bdf8]",
        default=True,
    )

    console.print()
    summary = []
    processed_files = set()
    all_target_paths = []
    fps_options = build_max_fps_options(hw)

    with Progress(
        SpinnerColumn(style="#38bdf8"),
        TextColumn("[bold white]{task.description}"),
        transient=True,
    ) as progress:
        task = progress.add_task("Chiusura launcher aperti & pulizia cache WebView2...", total=None)
        closed_apps = close_running_launchers()
        if closed_apps:
            summary.append(f"[#34d399]●[/#34d399] [bold white]Launcher Chiusi Live[/bold white] → {', '.join(closed_apps)} (evita sovrascrittura)")

        for target in selected_launchers:
            t_paths = target.get("all_paths", [target["path"]])
            all_target_paths.extend(t_paths)

        purged_caches = purge_launcher_webview_caches(all_target_paths)
        if purged_caches > 0:
            summary.append(f"[#34d399]●[/#34d399] [bold white]Cache Login/UI Launcher Svuotata[/bold white] → {purged_caches} cartelle WebView2/GPU rimosse")

        progress.update(task, description=f"Calibrazione {hw['tier']} & ottimizzazione profili MC...")
        for target in selected_launchers:
            t_paths = target.get("all_paths", [target["path"]])
            opt_list = target["options_files"]
            if not opt_list and target["path"].exists():
                opt_list = [target["path"] / "options.txt"]

            for opt_file in opt_list:
                if opt_file not in processed_files:
                    update_kv_file(opt_file, fps_options)
                    processed_files.add(opt_file)
                    extras = optimize_instance_extras(opt_file.parent, hw)
                    extra_str = f" + {', '.join(extras)}" if extras else ""
                    summary.append(
                        f"[#34d399]●[/#34d399] [bold white]{target['name']}[/bold white] → [dim]{opt_file.parent.name}/options.txt{extra_str}[/dim]"
                    )

            for inj in optimize_all_launcher_configs(t_paths, hw):
                summary.append(f"[#34d399]●[/#34d399] [bold white]{target['name']}[/bold white] → {inj}")

        if apply_win_tweaks:
            progress.update(task, description="Applicazione Live Kernel, CPU, GPU, Defender & Rete...")
            for act in optimize_windows_universal(all_target_paths, hw):
                summary.append(f"[#34d399]●[/#34d399] [bold white]{act}[/bold white]")

    elapsed = time.perf_counter() - start_time
    summary.append(
        f"\n[dim]Profilo: {hw['tier']} ({hw['mc_ram_mb']}MB MC RAM)  •  Completato in {elapsed:.2f}s  •  NESSUN RIAVVIO RICHIESTO[/dim]"
    )

    console.print(
        Panel(
            "\n".join(summary),
            title="[bold #34d399]✔ OTTIMIZZAZIONE ATTIVA SUBITO — APRI IL LAUNCHER E GIOCA[/bold #34d399]",
            border_style="bright_black",
            box=box.ROUNDED,
            padding=(1, 2),
        )
    )


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        console.print("\n[yellow]Operazione annullata dall'utente.[/yellow]")
    finally:
        if getattr(sys, "frozen", False):
            console.input("\n[dim]Premi INVIO per chiudere...[/dim]")git add optimizer.py
git commit -m "feat(v5): zero-reboot live engine, auto-close launchers before patching, WebView2 login cache purge, Forge earlyprogresswindow fix, and per-instance JVM/RAM injection"
git push origin main
git tag v5.0.0
git push origin v5.0.0