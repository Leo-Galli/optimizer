#!/usr/bin/env python3
"""
OPTIMIZER by LeoGalli
Max Monitor Refresh Rate (Hz), Ultra-Fast Version/Pack Loader & Max Minecraft FPS
"""

import ctypes
import json
import os
import platform
import re
import shutil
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

# --- WIN32 DISPLAY API ---
ENUM_CURRENT_SETTINGS = -1
CDS_UPDATEREGISTRY = 0x00000001
DISP_CHANGE_SUCCESSFUL = 0
DISPLAY_DEVICE_ATTACHED_TO_DESKTOP = 0x00000001
DM_DISPLAYFREQUENCY = 0x00400000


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


def relaunch_as_admin():
    if getattr(sys, "frozen", False):
        exe = sys.executable
        params = " ".join(f'"{a}"' for a in sys.argv[1:])
    else:
        exe = sys.executable
        params = " ".join(f'"{a}"' for a in sys.argv)
    ctypes.windll.shell32.ShellExecuteW(None, "runas", exe, params, None, 1)
    sys.exit(0)


def clear_screen():
    os.system("cls" if os.name == "nt" else "clear")


def render_header():
    clear_screen()
    logo_text = Text()
    for idx, line in enumerate(LOGO_LINES):
        logo_text.append(line + "\n", style=f"bold {GRADIENT_COLORS[idx]}")

    cpu_cores = os.cpu_count() or 4
    priv_style = "bold #34d399" if is_admin() else "bold #fbbf24"
    priv_label = "ADMIN (FULL KERNEL + DEFENDER)" if is_admin() else "USER MODE"

    meta = Text.assemble(
        ("  by ", "dim white"),
        ("LeoGalli", "bold #c9a227"),
        ("   •   ", "bright_black"),
        (f"Win {platform.release()} ({cpu_cores}T)", "dim #8fa3d9"),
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
    "mipmapLevels": "0",  # Elimina il rallentamento CPU nel reload dei Resource Pack
    "biomeBlendRadius": "0",
    "simulationDistance": "5",
    "renderDistance": "8",
    "entityDistanceScaling": "0.5",
    "glDebugVerbosity": "0",
    "narrator": "0",  # Evita il freeze iniziale di Windows SAPI TTS all'avvio
    "onboardAccessibility": "false",
    "skipMultiplayerWarning": "true",
    "realmsNotifications": "false",
    "telemetryOptInExtra": "false",
    "tutorialStep": "none",
    "useNativeTransport": "true",
    "snooperEnabled": "false",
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
    bak = path.with_suffix(path.suffix + ".bak")
    if not bak.exists():
        shutil.copy2(path, bak)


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
    """Rimuove vecchi log compressi e crash-report che rallentano la scansione dei launcher."""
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

    # 1. OptiFine optionsof.txt
    of_file = instance_dir / "optionsof.txt"
    if of_file.exists():
        try:
            update_kv_file(of_file, OPTIFINE_FAST_OPTIONS)
            extras.append("OptiFine")
        except Exception:
            pass

    # 2. Sodium config/sodium-options.json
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

    # 3. ImmediatelyFast config/immediatelyfast.json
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

    # 4. Forge splash.properties (velocizza caricamento pack/mod)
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

    # 5. Forge fml.toml (sblocca maxThreads per caricamento parallelo delle mod)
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

    # 6. Pulizia vecchi log/crash-reports
    cleaned = clean_stale_logs_and_caches(instance_dir)
    if cleaned > 0:
        extras.append(f"-{cleaned} old logs")

    return extras


def optimize_launcher_jvm(launcher_path: Path) -> bool:
    jvm_args = build_fast_jvm_args()

    # A. Minecraft Launcher Ufficiale
    profiles_file = launcher_path / "launcher_profiles.json"
    if profiles_file.exists():
        try:
            backup_file(profiles_file)
            data = json.loads(profiles_file.read_text(encoding="utf-8"))
            profiles = data.get("profiles", {})
            for _, profile in profiles.items():
                current_args = profile.get("javaArgs", "-Xmx4G")
                ram_flag = next(
                    (arg for arg in current_args.split() if arg.startswith("-Xmx")),
                    "-Xmx4G",
                )
                profile["javaArgs"] = f"{ram_flag} {jvm_args}"
            profiles_file.write_text(json.dumps(data, indent=2), encoding="utf-8")
            return True
        except Exception:
            return False

    # B. Prism Launcher / MultiMC
    for cfg_name in ("prismlauncher.cfg", "multimc.cfg"):
        cfg_file = launcher_path / cfg_name
        if cfg_file.exists():
            try:
                backup_file(cfg_file)
                lines = cfg_file.read_text(encoding="utf-8", errors="ignore").splitlines()
                updated = False
                new_lines = []
                for line in lines:
                    if line.startswith("JvmArgs="):
                        new_lines.append(f"JvmArgs={jvm_args}")
                        updated = True
                    else:
                        new_lines.append(line)
                if not updated:
                    new_lines.append(f"JvmArgs={jvm_args}")
                cfg_file.write_text("\n".join(new_lines) + "\n", encoding="utf-8")
                return True
            except Exception:
                return False

    # C. ATLauncher
    atl_cfg = launcher_path / "configs" / "ATLauncher.json"
    if atl_cfg.exists():
        try:
            backup_file(atl_cfg)
            data = json.loads(atl_cfg.read_text(encoding="utf-8"))
            data["javaParameters"] = jvm_args
            atl_cfg.write_text(json.dumps(data, indent=2), encoding="utf-8")
            return True
        except Exception:
            return False

    return False


# --- MODULE 4: DEEP WINDOWS, DEFENDER, GPU & NETWORK ENGINE ---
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


def optimize_windows_gaming(target_paths: list[Path]) -> list[str]:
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

    # 2. Attiva Windows Game Mode
    try:
        gb_key = winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\GameBar")
        winreg.SetValueEx(gb_key, "AutoGameModeEnabled", 0, winreg.REG_DWORD, 1)
        winreg.SetValueEx(gb_key, "AllowAutoGameMode", 0, winreg.REG_DWORD, 1)
        winreg.CloseKey(gb_key)
        actions.append("Windows Game Mode: Attivato")
    except Exception:
        pass

    # 3. Disattiva Xbox Game DVR & FSE Bottlenecks
    try:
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
        actions.append("Xbox Game DVR & AppCapture: Disattivati")
    except Exception:
        pass

    # 4. Disattiva trasparenze UI e app in background per liberare RAM/VRAM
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

    # 5. Piano energetico Prestazioni Elevate
    try:
        subprocess.run(
            ["powercfg", "/duplicatescheme", "e9a42b02-d5df-448d-aa00-03f14749eb61"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
        res = subprocess.run(
            ["powercfg", "/setactive", "8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
        if res.returncode == 0:
            actions.append("Piano Energetico Windows: Prestazioni Elevate")
    except Exception:
        pass

    # 6. Flush DNS Cache (accelera login Microsoft/Mojang)
    try:
        res = subprocess.run(
            ["ipconfig", "/flushdns"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
        if res.returncode == 0:
            actions.append("Cache DNS svuotata (login/auth istantaneo)")
    except Exception:
        pass

    # 7. DEEP KERNEL + WINDOWS DEFENDER EXCLUSIONS (ADMIN)
    if is_admin():
        # 7a. Esclusione Windows Defender per javaw.exe e cartelle Minecraft (elimina il lag nel caricamento pack/mod!)
        try:
            unique_dirs = {str(p) for p in target_paths if p.exists()}
            ps_cmds = ['Add-MpPreference -ExclusionProcess "javaw.exe" -ErrorAction SilentlyContinue']
            for d in unique_dirs:
                ps_cmds.append(f'Add-MpPreference -ExclusionPath "{d}" -ErrorAction SilentlyContinue')
            res = subprocess.run(
                ["powershell", "-NoProfile", "-Command", "; ".join(ps_cmds)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
            )
            if res.returncode == 0:
                actions.append(f"Defender Exclusion: javaw.exe + {len(unique_dirs)} cartelle MC (Fast Pack Load)")
        except Exception:
            pass

        # 7b. CPU & I/O High Priority permanente per javaw.exe tramite IFEO
        try:
            ifeo_key = winreg.CreateKey(
                winreg.HKEY_LOCAL_MACHINE,
                r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Image File Execution Options\javaw.exe\PerfOptions",
            )
            winreg.SetValueEx(ifeo_key, "CpuPriorityClass", 0, winreg.REG_DWORD, 3)  # High
            winreg.SetValueEx(ifeo_key, "IoPriority", 0, winreg.REG_DWORD, 3)  # High
            winreg.CloseKey(ifeo_key)
            actions.append("IFEO Kernel Priority: CPU & Disco ALTA per javaw.exe")
        except Exception:
            pass

        # 7c. Hardware-Accelerated GPU Scheduling (HAGS) + Disattiva Power Throttling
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
            actions.append("HAGS (GPU Scheduling) & No Power Throttling: Attivati")
        except Exception:
            pass

        # 7d. MMCSS & Network Throttling Off
        try:
            mm_key = winreg.OpenKey(
                winreg.HKEY_LOCAL_MACHINE,
                r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Multimedia\SystemProfile",
                0,
                winreg.KEY_SET_VALUE,
            )
            winreg.SetValueEx(mm_key, "NetworkThrottlingIndex", 0, winreg.REG_DWORD, 0xFFFFFFFF)
            winreg.SetValueEx(mm_key, "SystemResponsiveness", 0, winreg.REG_DWORD, 0)
            winreg.CloseKey(mm_key)
            actions.append("MMCSS & Network Throttling: Ottimizzati")
        except Exception:
            pass

    return actions


# --- MAIN TUI FLOW ---
def main():
    if os.name != "nt":
        console.print("[bold red]Errore:[/bold red] Optimizer supporta solo Windows.")
        sys.exit(1)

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
        "[bold #38bdf8]Ottimizza TUTTI i launcher rilevati[/bold #38bdf8]",
        "[dim]All[/dim]",
        "[dim]Applica a tutte le configurazioni trovate[/dim]",
    )
    launcher_table.add_row(
        "[M]",
        "[bold #a5b4fc]Percorso Manuale[/bold #a5b4fc]",
        "[dim]Custom[/dim]",
        "[dim]Inserisci manualmente la cartella del client[/dim]",
    )
    if not is_admin():
        launcher_table.add_row(
            "[E]",
            "[bold #fbbf24]Riavvia come Amministratore (Consigliato)[/bold #fbbf24]",
            "[dim]UAC[/dim]",
            "[dim]Sblocca Defender Exclusion (caricamento pack 3x più veloce) + CPU High Priority[/dim]",
        )

    console.print(launcher_table)

    valid_choices = [str(i) for i in range(1, len(launchers) + 1)] + ["a", "A", "m", "M"]
    if not is_admin():
        valid_choices += ["e", "E"]

    raw_choice = Prompt.ask(
        "\n[bold #38bdf8]❯ Seleziona il client da ottimizzare[/bold #38bdf8]",
        choices=valid_choices,
        default="1" if launchers else "M",
        show_choices=False,
    ).strip().upper()

    if raw_choice == "E" and not is_admin():
        relaunch_as_admin()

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
        "[bold #38bdf8]❯ Applicare tweak Windows (GPU High-Perf + Game Mode + Fast DNS + System)?[/bold #38bdf8]",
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
        task = progress.add_task("Ottimizzazione fast-boot, pack loader & FPS...", total=None)

        for target in selected_launchers:
            all_target_paths.extend(target.get("all_paths", [target["path"]]))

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

            if optimize_launcher_jvm(target["path"]):
                summary.append(
                    f"[#34d399]●[/#34d399] [bold white]{target['name']}[/bold white] → Flag JVM Multi-Thread & Fast-Login iniettati"
                )

        if apply_win_tweaks:
            progress.update(task, description="Applicazione tweak Windows, GPU & Kernel...")
            for act in optimize_windows_gaming(all_target_paths):
                summary.append(f"[#34d399]●[/#34d399] [bold white]{act}[/bold white]")

    if not is_admin():
        summary.append(
            "\n[#fbbf24]ℹ Suggerimento:[/#fbbf24] [dim]Avvia con [bold][E] Amministratore[/bold] per sbloccare l'esclusione Windows Defender e la priorità CPU/I/O.[/dim]"
        )

    elapsed = time.perf_counter() - start_time
    summary.append(f"\n[dim]Tempo totale di esecuzione: {elapsed:.2f}s  •  Backup salvati come .bak[/dim]")

    console.print(
        Panel(
            "\n".join(summary),
            title="[bold #34d399]✔ OTTIMIZZAZIONE COMPLETATA[/bold #34d399]",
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