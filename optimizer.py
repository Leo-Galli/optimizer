#!/usr/bin/env python3
"""
OPTIMIZER v2.0 by LeoGalli
Max Monitor Hz, Instant Login/Pack Loader, Kernel/GPU/RAM Boost & Max Minecraft FPS
"""

import ctypes
import ctypes.wintypes
import json
import os
import platform
import re
import shutil
import sqlite3
import subprocess
import sys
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

# --- WIN32 DISPLAY & MEMORY API ---
ENUM_CURRENT_SETTINGS = -1
CDS_UPDATEREGISTRY = 0x00000001
DISP_CHANGE_SUCCESSFUL = 0
DISPLAY_DEVICE_ATTACHED_TO_DESKTOP = 0x00000001
DM_DISPLAYFREQUENCY = 0x00400000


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
    """Richiede automaticamente UAC Admin all'avvio per sbloccare tutte le ottimizzazioni."""
    if is_admin() or "--no-uac" in sys.argv:
        return
    try:
        if getattr(sys, "frozen", False):
            exe = sys.executable
            params = " ".join(f'"{a}"' for a in sys.argv[1:]) + " --no-uac"
        else:
            exe = sys.executable
            params = " ".join(f'"{a}"' for a in sys.argv) + " --no-uac"
        ret = ctypes.windll.shell32.ShellExecuteW(None, "runas", exe, params.strip(), None, 1)
        if ret > 32:
            sys.exit(0)
    except Exception:
        pass


def get_system_ram_gb() -> int:
    try:
        mem = MEMORYSTATUSEX()
        mem.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(mem))
        return max(4, round(mem.ullTotalPhys / (1024**3)))
    except Exception:
        return 8


def get_optimal_mc_ram_mb() -> int:
    total_gb = get_system_ram_gb()
    if total_gb <= 4:
        return 2048
    if total_gb <= 8:
        return 4096
    if total_gb <= 16:
        return 6144
    return 8192


def clear_screen():
    os.system("cls" if os.name == "nt" else "clear")


def render_header():
    clear_screen()
    logo_text = Text()
    for idx, line in enumerate(LOGO_LINES):
        logo_text.append(line + "\n", style=f"bold {GRADIENT_COLORS[idx]}")

    cores = os.cpu_count() or 4
    ram_gb = get_system_ram_gb()
    priv_style = "bold #34d399" if is_admin() else "bold #fbbf24"
    priv_label = "ADMIN • OP KERNEL MODE" if is_admin() else "USER MODE (LIMITED)"

    meta = Text.assemble(
        ("  by ", "dim white"),
        ("LeoGalli", "bold #c9a227"),
        ("   •   ", "bright_black"),
        (f"{cores} Threads / {ram_gb}GB RAM", "dim #8fa3d9"),
        ("   •   ", "bright_black"),
        (priv_label, priv_style),
    )

    console.print()
    console.print(Align.center(logo_text))
    console.print(Align.center(meta))
    console.print(Rule(style="bright_black"))


# --- MODULE 1: MONITOR HZ MAXER ---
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

            if (
                mode.dmPelsWidth == cur_w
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
                status = f"[bold red]✖ Errore Win32 ({res})[/bold red]"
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


# --- MODULE 2: UNIVERSAL LAUNCHER DETECTOR ---
def find_options_in_root(root: Path, shared_mc_options: Path | None = None) -> list[Path]:
    found = set()
    if not root.exists():
        return []

    direct = root / "options.txt"
    if direct.exists():
        found.add(direct)

    sub_dirs = ["instances", "profiles", "Instances", "offline", "game", "minecraft", ".minecraft"]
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
        ("Modrinth App", [appdata / "ModrinthApp", appdata / "com.modrinth.theseus"], False),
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
            "SKlauncher / TLauncher / Salwyrr",
            [appdata / ".sklauncher", appdata / ".tlauncher", appdata / ".salwyrr"],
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


# --- MODULE 3: ULTRA-FAST LOGIN, PACK LOADING & MAX FPS ---
MAX_FPS_OPTIONS = {
    "enableVsync": "false",
    "maxFps": "260",
    "graphicsMode": "0",
    "ao": "0",
    "particles": "2",
    "renderClouds": '"false"',
    "entityShadows": "false",
    "mipmapLevels": "0",  # 0 = caricamento pack istantaneo senza stitching CPU
    "biomeBlendRadius": "0",
    "simulationDistance": "5",
    "renderDistance": "8",
    "entityDistanceScaling": "0.5",
    "glDebugVerbosity": "0",
    "narrator": "0",  # Elimina blocco Windows TTS all'avvio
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
    "glintSpeed": "0.0",  # Elimina lag degli oggetti incantati su iGPU
    "glintStrength": "0.0",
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
}


def build_fast_jvm_args() -> str:
    cores = os.cpu_count() or 4
    gc_threads = max(2, min(cores, 12))
    conc_threads = max(1, gc_threads // 4)
    return (
        f"-XX:+UseG1GC -XX:+ParallelRefProcEnabled -XX:ParallelGCThreads={gc_threads} "
        f"-XX:ConcGCThreads={conc_threads} -XX:MaxGCPauseMillis=100 "
        "-XX:+UnlockExperimentalVMOptions -XX:+UnlockDiagnosticVMOptions "
        "-XX:+DisableExplicitGC -XX:+UseStringDeduplication "
        "-XX:G1NewSizePercent=20 -XX:G1MaxNewSizePercent=40 -XX:G1HeapRegionSize=8M "
        "-XX:G1ReservePercent=15 -XX:G1HeapWastePercent=5 -XX:G1MixedGCCountTarget=4 "
        "-XX:InitiatingHeapOccupancyPercent=15 -XX:G1MixedGCLiveThresholdPercent=90 "
        "-XX:SurvivorRatio=32 -XX:+PerfDisableSharedMem -XX:+AlwaysActAsServerClassMachine "
        "-Djava.net.preferIPv4Stack=true -Djava.net.preferIPv6Addresses=false "
        "-Dfml.readTimeout=120 -Dfml.ignoreInvalidMinecraftCertificates=true "
        "-Dfml.ignorePatchDiscrepancies=true"
    )


def backup_file(path: Path):
    try:
        bak = path.with_suffix(path.suffix + ".bak")
        if not bak.exists():
            shutil.copy2(path, bak)
    except Exception:
        pass


def update_kv_file(file_path: Path, updates: dict[str, str]):
    backup_file(file_path)
    lines = file_path.read_text(encoding="utf-8", errors="ignore").splitlines()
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


def optimize_instance_extras(instance_dir: Path) -> list[str]:
    extras = []
    cores = os.cpu_count() or 4

    # 1. OptiFine
    of_file = instance_dir / "optionsof.txt"
    if of_file.exists():
        try:
            update_kv_file(of_file, OPTIFINE_FAST_OPTIONS)
            extras.append("OptiFine")
        except Exception:
            pass

    # 2. Sodium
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
            perf["chunk_builder_threads"] = max(2, cores - 2)
            qual = s_data.setdefault("quality", {})
            qual["enable_vignette"] = False
            sodium_file.write_text(json.dumps(s_data, indent=2), encoding="utf-8")
            extras.append("Sodium")
        except Exception:
            pass

    # 3. ImmediatelyFast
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

    # 4. ModernFix (caricamento dinamico risorse e texture stitching istantaneo)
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

    # 5. Forge splash.properties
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

    # 6. Forge fml.toml (sblocca maxThreads per caricamento parallelo delle mod)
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


def optimize_all_launcher_configs(target_paths: list[Path]) -> list[str]:
    """Inietta RAM ottimale + JVM Fast-Boot in tutti i launcher supportati (Modrinth DB, Lunar, Feather, Prism, Ufficiale)."""
    injected = []
    jvm_args = build_fast_jvm_args()
    ram_mb = get_optimal_mc_ram_mb()
    ram_gb = ram_mb // 1024

    for base_path in target_paths:
        # 1. Official Launcher & CurseForge Install/launcher_profiles.json
        for prof_path in (base_path / "launcher_profiles.json", base_path / "Install" / "launcher_profiles.json"):
            if prof_path.exists():
                try:
                    backup_file(prof_path)
                    data = json.loads(prof_path.read_text(encoding="utf-8"))
                    for _, profile in data.get("profiles", {}).items():
                        profile["javaArgs"] = f"-Xmx{ram_gb}G -Xms{max(1, ram_gb // 2)}G {jvm_args}"
                    prof_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
                    injected.append(f"Launcher Profiles ({ram_gb}GB RAM + Fast JVM)")
                except Exception:
                    pass

        # 2. Modrinth App SQLite DB (app.db)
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
                    if "extra_launch_args" in cols:
                        updates.append("extra_launch_args = ?")
                        params.append(jvm_args)
                    elif "custom_java_args" in cols:
                        updates.append("custom_java_args = ?")
                        params.append(jvm_args)
                    if updates:
                        cur.execute(f"UPDATE settings SET {', '.join(updates)}", params)

                if "profiles" in tables:
                    cur.execute("PRAGMA table_info(profiles)")
                    p_cols = {r[1] for r in cur.fetchall()}
                    if "memory" in p_cols:
                        cur.execute("UPDATE profiles SET memory = ? WHERE memory IS NULL OR memory < ?", (ram_mb, ram_mb))

                conn.commit()
                conn.close()
                injected.append(f"Modrinth App DB ({ram_gb}GB RAM + Fast JVM)")
            except Exception:
                pass

        # 3. Lunar Client (settings/game/launcher.json)
        lunar_cfg = base_path / "settings" / "game" / "launcher.json"
        if lunar_cfg.exists():
            try:
                backup_file(lunar_cfg)
                l_data = json.loads(lunar_cfg.read_text(encoding="utf-8"))
                if "allocatedMemory" in l_data:
                    l_data["allocatedMemory"] = ram_mb
                if "jvmArgs" in l_data:
                    l_data["jvmArgs"] = jvm_args
                lunar_cfg.write_text(json.dumps(l_data, indent=2), encoding="utf-8")
                injected.append(f"Lunar Client ({ram_gb}GB RAM + Fast JVM)")
            except Exception:
                pass

        # 4. Feather Client (user-settings.json)
        feather_cfg = base_path / "user-settings.json"
        if feather_cfg.exists():
            try:
                backup_file(feather_cfg)
                f_data = json.loads(feather_cfg.read_text(encoding="utf-8"))
                if isinstance(f_data, dict):
                    if "ram" in f_data:
                        f_data["ram"] = ram_mb
                    if "jvmArgs" in f_data:
                        f_data["jvmArgs"] = jvm_args
                    feather_cfg.write_text(json.dumps(f_data, indent=2), encoding="utf-8")
                    injected.append(f"Feather Client ({ram_gb}GB RAM + Fast JVM)")
            except Exception:
                pass

        # 5. Prism Launcher / MultiMC
        for cfg_name in ("prismlauncher.cfg", "multimc.cfg"):
            cfg_file = base_path / cfg_name
            if cfg_file.exists():
                try:
                    backup_file(cfg_file)
                    lines = cfg_file.read_text(encoding="utf-8", errors="ignore").splitlines()
                    kv = {"JvmArgs": jvm_args, "MaxMemAlloc": str(ram_mb), "MinMemAlloc": str(ram_mb // 2)}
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
                    injected.append(f"{cfg_name} ({ram_gb}GB RAM + Fast JVM)")
                except Exception:
                    pass

    return list(dict.fromkeys(injected))


# --- MODULE 4: DEEP WINDOWS KERNEL, RAM PURGE, GPU & NETWORK ENGINE ---
def purge_standby_ram() -> int:
    """Libera RAM occupata da processi in background tramite Win32 EmptyWorkingSet."""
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
    return sorted(found)


def optimize_windows_op(target_paths: list[Path]) -> list[str]:
    actions = []

    # 1. Forza GPU ad Alte Prestazioni su tutti i runtime javaw.exe
    try:
        javaw_list = find_java_executables()
        if javaw_list:
            gpu_key = winreg.CreateKey(
                winreg.HKEY_CURRENT_USER, r"Software\Microsoft\DirectX\UserGpuPreferences"
            )
            for j_exe in javaw_list:
                winreg.SetValueEx(gpu_key, str(j_exe), 0, winreg.REG_SZ, "GpuPreference=2;")
            winreg.CloseKey(gpu_key)
            actions.append(f"GPU Alte Prestazioni forzata su {len(javaw_list)} runtime Java")
    except Exception:
        pass

    # 2. Attiva Windows Game Mode & disattiva Game DVR / FSE
    try:
        gb_key = winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\GameBar")
        winreg.SetValueEx(gb_key, "AutoGameModeEnabled", 0, winreg.REG_DWORD, 1)
        winreg.SetValueEx(gb_key, "AllowAutoGameMode", 0, winreg.REG_DWORD, 1)
        winreg.CloseKey(gb_key)

        key = winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"System\GameConfigStore")
        winreg.SetValueEx(key, "GameDVR_Enabled", 0, winreg.REG_DWORD, 0)
        winreg.SetValueEx(key, "GameDVR_FSEBehaviorMode", 0, winreg.REG_DWORD, 2)
        winreg.SetValueEx(key, "GameDVR_HonorUserFSEBehaviorMode", 0, winreg.REG_DWORD, 1)
        winreg.CloseKey(key)

        key2 = winreg.CreateKey(
            winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Windows\CurrentVersion\GameDVR"
        )
        winreg.SetValueEx(key2, "AppCaptureEnabled", 0, winreg.REG_DWORD, 0)
        winreg.CloseKey(key2)
        actions.append("Game Mode ON + Xbox Game DVR & FSE Bottleneck OFF")
    except Exception:
        pass

    # 3. Disattiva trasparenze UI, animazioni inutili e app in background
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
        actions.append("Background Apps & UI Transparency: Disattivati")
    except Exception:
        pass

    # 4. Sblocca Ultimate Performance + 100% CPU Min/Max State + Unpark All CPU Cores
    try:
        subprocess.run(
            ["powercfg", "/duplicatescheme", "e9a42b02-d5df-448d-aa00-03f14749eb61"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
        subprocess.run(
            ["powercfg", "/setactive", "e9a42b02-d5df-448d-aa00-03f14749eb61"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
        # Disattiva Core Parking e forza CPU al 100% su AC e Batteria
        power_cmds = [
            ["powercfg", "-setacvalueindex", "SCHEME_CURRENT", "SUB_PROCESSOR", "PROCTHROTTLEMIN", "100"],
            ["powercfg", "-setdcvalueindex", "SCHEME_CURRENT", "SUB_PROCESSOR", "PROCTHROTTLEMIN", "100"],
            ["powercfg", "-setacvalueindex", "SCHEME_CURRENT", "SUB_PROCESSOR", "CPMINCORES", "100"],
            ["powercfg", "-setdcvalueindex", "SCHEME_CURRENT", "SUB_PROCESSOR", "CPMINCORES", "100"],
            ["powercfg", "-setactive", "SCHEME_CURRENT"],
        ]
        for cmd in power_cmds:
            subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
        actions.append("Ultimate Performance + All CPU Cores Unparked (100%)")
    except Exception:
        pass

    # 5. Pulizia immediata RAM (EmptyWorkingSet)
    trimmed = purge_standby_ram()
    if trimmed > 0:
        actions.append(f"RAM Liberata: ottimizzati {trimmed} processi in background")

    # 6. ADMIN KERNEL, DEFENDER, GPU DRIVER & NETWORK BOOST
    if is_admin():
        # 6a. Esclusioni Windows Defender (elimina lag caricamento pack/mod)
        try:
            unique_dirs = {str(p) for p in target_paths if p.exists()}
            ps_cmds = [
                'Add-MpPreference -ExclusionProcess "javaw.exe" -ErrorAction SilentlyContinue',
                'Add-MpPreference -ExclusionProcess "java.exe" -ErrorAction SilentlyContinue',
            ]
            for d in unique_dirs:
                ps_cmds.append(f'Add-MpPreference -ExclusionPath "{d}" -ErrorAction SilentlyContinue')
            res = subprocess.run(
                ["powershell", "-NoProfile", "-Command", "; ".join(ps_cmds)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
            )
            if res.returncode == 0:
                actions.append(f"Windows Defender Exclusion: Java + {len(unique_dirs)} cartelle MC")
        except Exception:
            pass

        # 6b. IFEO CPU & I/O High Priority permanente per javaw.exe
        try:
            ifeo_key = winreg.CreateKey(
                winreg.HKEY_LOCAL_MACHINE,
                r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Image File Execution Options\javaw.exe\PerfOptions",
            )
            winreg.SetValueEx(ifeo_key, "CpuPriorityClass", 0, winreg.REG_DWORD, 3)
            winreg.SetValueEx(ifeo_key, "IoPriority", 0, winreg.REG_DWORD, 3)
            winreg.CloseKey(ifeo_key)
            actions.append("Kernel IFEO Priority: CPU & Disco ALTA per javaw.exe")
        except Exception:
            pass

        # 6c. Timer Kernel & HPET Fix (elimina micro-stutter e raddoppia stabilità frame)
        try:
            subprocess.run(["bcdedit", "/set", "disabledynamictick", "yes"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
            subprocess.run(["bcdedit", "/deletevalue", "useplatformclock"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
            actions.append("Kernel Timer & HPET Bottleneck: Ottimizzati")
        except Exception:
            pass

        # 6d. HAGS + Power Throttling Off
        try:
            gfx_key = winreg.CreateKey(
                winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\GraphicsDrivers"
            )
            winreg.SetValueEx(gfx_key, "HwSchMode", 0, winreg.REG_DWORD, 2)
            winreg.CloseKey(gfx_key)

            pt_key = winreg.CreateKey(
                winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Power\PowerThrottling"
            )
            winreg.SetValueEx(pt_key, "PowerThrottlingOff", 0, winreg.REG_DWORD, 1)
            winreg.CloseKey(pt_key)
            actions.append("HAGS GPU Scheduling & No Power Throttling: Attivati")
        except Exception:
            pass

        # 6e. AMD Radeon Shader Cache & ULPS Off (elimina calo clock iGPU/GPU AMD)
        try:
            amd_patched = False
            for idx in ("0000", "0001", "0002"):
                umd_path = rf"SYSTEM\CurrentControlSet\Control\Class\{{4d36e968-e325-11ce-bfc1-08002be10318}}\{idx}\UMD"
                try:
                    umd_key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, umd_path, 0, winreg.KEY_SET_VALUE)
                    winreg.SetValueEx(umd_key, "ShaderCache", 0, winreg.REG_BINARY, b"\x32\x00")
                    winreg.SetValueEx(umd_key, "FlipQueueSize", 0, winreg.REG_BINARY, b"\x31\x00")
                    winreg.CloseKey(umd_key)
                    amd_patched = True
                except Exception:
                    pass
                drv_path = rf"SYSTEM\CurrentControlSet\Control\Class\{{4d36e968-e325-11ce-bfc1-08002be10318}}\{idx}"
                try:
                    drv_key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, drv_path, 0, winreg.KEY_SET_VALUE)
                    winreg.SetValueEx(drv_key, "EnableUlps", 0, winreg.REG_DWORD, 0)
                    winreg.CloseKey(drv_key)
                except Exception:
                    pass
            if amd_patched:
                actions.append("AMD GPU Driver: Shader Cache Always-On + ULPS Off")
        except Exception:
            pass

        # 6f. Fast Auth & Network Stack (Cloudflare DNS 1.1.1.1 + TCP Low Latency + ECN Off)
        try:
            subprocess.run(["netsh", "int", "tcp", "set", "global", "ecncapability=disabled"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
            subprocess.run(["netsh", "int", "tcp", "set", "global", "autotuninglevel=normal"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
            ps_dns = (
                'Get-NetAdapter | Where-Object {$_.Status -eq "Up"} | '
                'ForEach-Object { Set-DnsClientServerAddress -InterfaceIndex $_.ifIndex -ServerAddresses ("1.1.1.1","1.0.0.1") -ErrorAction SilentlyContinue }'
            )
            subprocess.run(["powershell", "-NoProfile", "-Command", ps_dns], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
            subprocess.run(["ipconfig", "/flushdns"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)

            mm_key = winreg.OpenKey(
                winreg.HKEY_LOCAL_MACHINE,
                r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Multimedia\SystemProfile",
                0,
                winreg.KEY_SET_VALUE,
            )
            winreg.SetValueEx(mm_key, "NetworkThrottlingIndex", 0, winreg.REG_DWORD, 0xFFFFFFFF)
            winreg.SetValueEx(mm_key, "SystemResponsiveness", 0, winreg.REG_DWORD, 0)
            winreg.CloseKey(mm_key)
            actions.append("Network & Fast-Login: DNS 1.1.1.1 + TCP No-Stall + MMCSS")
        except Exception:
            pass

        # 6g. Stop servizi telemetria pesanti su disco/CPU
        for svc in ("DiagTrack", "RetailDemo", "MapsBroker"):
            try:
                subprocess.run(["sc", "stop", svc], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
                subprocess.run(["sc", "config", svc, "start=disabled"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
            except Exception:
                pass
        actions.append("Servizi Telemetria Windows: Disattivati")

    return actions


# --- MAIN TUI FLOW ---
def main():
    if os.name != "nt":
        console.print("[bold red]Errore:[/bold red] Optimizer supporta solo Windows.")
        sys.exit(1)

    ensure_admin_on_startup()
    start_time = time.perf_counter()
    render_header()

    # 1. DISPLAY HZ SECTION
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

    # 2. LAUNCHER DETECTION SECTION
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
        badge = f"[#34d399]{count} trovati[/#34d399]" if count > 0 else "[#fbbf24]0 (avvia 1 volta)[/#fbbf24]"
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
        selected_launchers = [{"name": f"Custom ({p.name})", "path": p, "all_paths": [p], "options_files": opts}]
    else:
        selected_launchers = [launchers[int(raw_choice) - 1]]

    apply_win_tweaks = Confirm.ask(
        "[bold #38bdf8]❯ Applicare Full OP System Boost (Unpark CPU + Defender + DNS 1.1.1.1 + RAM + GPU)?[/bold #38bdf8]",
        default=True,
    )

    # 3. EXECUTION & SUMMARY
    console.print()
    summary = []
    processed_files = set()
    all_target_paths = []

    with Progress(
        SpinnerColumn(style="#38bdf8"),
        TextColumn("[bold white]{task.description}"),
        transient=True,
    ) as progress:
        task = progress.add_task("Iniezione RAM, JVM Fast-Boot, Pack Loader & FPS...", total=None)

        for target in selected_launchers:
            t_paths = target.get("all_paths", [target["path"]])
            all_target_paths.extend(t_paths)

            for opt_file in target["options_files"]:
                if opt_file not in processed_files:
                    update_kv_file(opt_file, MAX_FPS_OPTIONS)
                    processed_files.add(opt_file)
                    extras = optimize_instance_extras(opt_file.parent)
                    extra_str = f" + {', '.join(extras)}" if extras else ""
                    summary.append(
                        f"[#34d399]●[/#34d399] [bold white]{target['name']}[/bold white] → [dim]{opt_file.parent.name}/options.txt{extra_str}[/dim]"
                    )

            if not target["options_files"]:
                summary.append(
                    f"[#fbbf24]▲[/#fbbf24] [bold white]{target['name']}[/bold white] → Nessun options.txt trovato (apri il gioco almeno una volta)"
                )

            for inj in optimize_all_launcher_configs(t_paths):
                summary.append(f"[#34d399]●[/#34d399] [bold white]{target['name']}[/bold white] → {inj}")

        if apply_win_tweaks:
            progress.update(task, description="Ottimizzazione Kernel, CPU Cores, GPU, Rete & RAM...")
            for act in optimize_windows_op(all_target_paths):
                summary.append(f"[#34d399]●[/#34d399] [bold white]{act}[/bold white]")

    elapsed = time.perf_counter() - start_time
    summary.append(f"\n[dim]Tempo totale di esecuzione: {elapsed:.2f}s  •  Backup salvati come .bak[/dim]")

    console.print(
        Panel(
            "\n".join(summary),
            title="[bold #34d399]✔ SISTEMA E MINECRAFT OTTIMIZZATI AL MASSIMO[/bold #34d399]",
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
            console.input("\n[dim]Premi INVIO per chiudere...[/dim]")