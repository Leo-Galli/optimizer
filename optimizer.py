#!/usr/bin/env python3
"""
OPTIMIZER by LeoGalli
Max Monitor Refresh Rate (Hz) & Minecraft FPS Optimizer
"""

import ctypes
import json
import os
import platform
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


def clear_screen():
    os.system("cls" if os.name == "nt" else "clear")


def render_header():
    clear_screen()
    logo_text = Text()
    for idx, line in enumerate(LOGO_LINES):
        logo_text.append(line + "\n", style=f"bold {GRADIENT_COLORS[idx]}")

    meta = Text.assemble(
        ("  by ", "dim white"),
        ("LeoGalli", "bold #c9a227"),
        ("   •   ", "bright_black"),
        (f"Windows {platform.release()}", "dim #8fa3d9"),
        ("   •   ", "bright_black"),
        ("Native Win32 + MC FPS Engine", "dim white"),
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
    """Ricerca ultra-rapida di options.txt senza scansionare cartelle pesanti (assets/libraries)."""
    found = set()
    if not root.exists():
        return []

    direct = root / "options.txt"
    if direct.exists():
        found.add(direct)

    # Sottocartelle tipiche di istanze/profili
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

    # Controllo rapido al primo livello di profondità
    for p in root.glob("*/options.txt"):
        found.add(p)
    for p in root.glob("*/.minecraft/options.txt"):
        found.add(p)

    # Fallback al file condiviso .minecraft/options.txt per client che lo usano (Lunar, Feather, Badlion, LabyMod)
    if not found and shared_mc_options and shared_mc_options.exists():
        found.add(shared_mc_options)

    return sorted(found)


def detect_launchers():
    appdata = Path(os.environ.get("APPDATA", ""))
    localappdata = Path(os.environ.get("LOCALAPPDATA", ""))
    userprofile = Path(os.environ.get("USERPROFILE", ""))

    vanilla_mc = appdata / ".minecraft"
    shared_opt = vanilla_mc / "options.txt" if (vanilla_mc / "options.txt").exists() else None

    # (Nome visualizzato, lista percorsi possibili, usa_fallback_shared_mc)
    launcher_specs = [
        (
            "Minecraft Launcher (Ufficiale)",
            [vanilla_mc],
            False,
        ),
        (
            "Lunar Client",
            [userprofile / ".lunarclient", localappdata / "Programs" / "Lunar Client"],
            True,
        ),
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
        (
            "Modrinth App",
            [
                appdata / "ModrinthApp",
                appdata / "com.modrinth.theseus",
            ],
            False,
        ),
        (
            "Feather Client / Dawn",
            [
                appdata / ".feather",
                appdata / "Feather",
                appdata / "Dawn",
                localappdata / "Programs" / "feather",
            ],
            True,
        ),
        (
            "Badlion Client",
            [
                appdata / "Badlion Client",
                localappdata / "Badlion Client",
            ],
            True,
        ),
        (
            "Prism Launcher",
            [
                appdata / "PrismLauncher",
                localappdata / "PrismLauncher",
            ],
            False,
        ),
        (
            "CurseForge",
            [
                userprofile / "curseforge" / "minecraft",
                Path("C:/CurseForge/minecraft"),
            ],
            False,
        ),
        (
            "LabyMod",
            [
                appdata / "LabyMod",
                vanilla_mc / "labymod-neo",
            ],
            True,
        ),
        (
            "MultiMC",
            [
                localappdata / "MultiMC",
                appdata / "MultiMC",
            ],
            False,
        ),
        (
            "ATLauncher",
            [appdata / "ATLauncher"],
            False,
        ),
        (
            "GDLauncher",
            [
                appdata / "gdlauncher_next",
                appdata / "gdlauncher",
            ],
            False,
        ),
        (
            "SKlauncher / TLauncher / Salwyrr",
            [
                appdata / ".sklauncher",
                appdata / ".tlauncher",
                appdata / ".salwyrr",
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
                "options_files": sorted(all_options),
                "is_shared": use_shared and len(all_options) == 1 and shared_opt in all_options,
            }
        )

    return detected


# --- MODULE 3: FPS & SYSTEM OPTIMIZATION ---
MAX_FPS_OPTIONS = {
    "enableVsync": "false",
    "maxFps": "260",
    "graphicsMode": "0",
    "ao": "0",
    "particles": "2",
    "renderClouds": '"false"',
    "entityShadows": "false",
    "mipmapLevels": "0",
    "biomeBlendRadius": "0",
    "simulationDistance": "5",
    "renderDistance": "8",
    "entityDistanceScaling": "0.5",
    "glDebugVerbosity": "0",
}

OPTIMIZED_JVM_ARGS = (
    "-XX:+UseG1GC -XX:+ParallelRefProcEnabled -XX:MaxGCPauseMillis=200 "
    "-XX:+UnlockExperimentalVMOptions -XX:+DisableExplicitGC -XX:+AlwaysPreTouch "
    "-XX:G1NewSizePercent=30 -XX:G1MaxNewSizePercent=40 -XX:G1HeapRegionSize=8M "
    "-XX:G1ReservePercent=20 -XX:G1HeapWastePercent=5 -XX:G1MixedGCCountTarget=4 "
    "-XX:InitiatingHeapOccupancyPercent=15 -XX:G1MixedGCLiveThresholdPercent=90 "
    "-XX:G1RSetUpdatingPauseTimePercent=5 -XX:SurvivorRatio=32 -XX:+PerfDisableSharedMem"
)


def optimize_options_txt(options_path: Path):
    backup_path = options_path.with_suffix(".txt.bak")
    if not backup_path.exists():
        shutil.copy2(options_path, backup_path)

    lines = options_path.read_text(encoding="utf-8", errors="ignore").splitlines()
    existing_keys = set()
    new_lines = []

    for line in lines:
        if ":" in line:
            key = line.split(":", 1)[0].strip()
            if key in MAX_FPS_OPTIONS:
                new_lines.append(f"{key}:{MAX_FPS_OPTIONS[key]}")
                existing_keys.add(key)
                continue
        new_lines.append(line)

    for key, val in MAX_FPS_OPTIONS.items():
        if key not in existing_keys:
            new_lines.append(f"{key}:{val}")

    options_path.write_text("\n".join(new_lines) + "\n", encoding="utf-8")


def optimize_official_jvm(mc_dir: Path):
    profiles_file = mc_dir / "launcher_profiles.json"
    if not profiles_file.exists():
        return False

    try:
        data = json.loads(profiles_file.read_text(encoding="utf-8"))
        profiles = data.get("profiles", {})
        for _, profile in profiles.items():
            current_args = profile.get("javaArgs", "-Xmx2G")
            ram_flag = next(
                (arg for arg in current_args.split() if arg.startswith("-Xmx")),
                "-Xmx4G",
            )
            profile["javaArgs"] = f"{ram_flag} {OPTIMIZED_JVM_ARGS}"
        profiles_file.write_text(json.dumps(data, indent=2), encoding="utf-8")
        return True
    except Exception:
        return False


def optimize_windows_gaming():
    actions = []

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

    try:
        key = winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"System\GameConfigStore")
        winreg.SetValueEx(key, "GameDVR_Enabled", 0, winreg.REG_DWORD, 0)
        winreg.CloseKey(key)

        key2 = winreg.CreateKey(
            winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Windows\CurrentVersion\GameDVR"
        )
        winreg.SetValueEx(key2, "AppCaptureEnabled", 0, winreg.REG_DWORD, 0)
        winreg.CloseKey(key2)
        actions.append("Xbox Game DVR & AppCapture: Disattivati")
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
        if count > 0:
            badge = f"[#34d399]{count} trovati[/#34d399]"
        else:
            badge = "[#fbbf24]0 (avvia 1 volta)[/#fbbf24]"

        launcher_table.add_row(
            f"[{idx}]",
            l["name"],
            badge,
            str(l["path"]),
        )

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

    console.print(launcher_table)

    valid_choices = [str(i) for i in range(1, len(launchers) + 1)] + ["a", "A", "m", "M"]
    raw_choice = Prompt.ask(
        "\n[bold #38bdf8]❯ Seleziona il client da ottimizzare[/bold #38bdf8]",
        choices=valid_choices,
        default="1" if launchers else "M",
        show_choices=False,
    ).strip().upper()

    selected_launchers = []
    if raw_choice == "A":
        selected_launchers = launchers
    elif raw_choice == "M":
        custom_dir = Prompt.ask("[bold #a5b4fc]❯ Incolla il percorso della cartella[/bold #a5b4fc]").strip('" ')
        p = Path(custom_dir)
        opts = find_options_in_root(p)
        selected_launchers = [{"name": f"Custom ({p.name})", "path": p, "options_files": opts}]
    else:
        selected_launchers = [launchers[int(raw_choice) - 1]]

    apply_win_tweaks = Confirm.ask(
        "[bold #38bdf8]❯ Applicare anche i tweak Windows (Prestazioni Elevate + No GameDVR)?[/bold #38bdf8]",
        default=True,
    )

    # 3. EXECUTION & SUMMARY
    console.print()
    summary = []
    processed_files = set()

    with Progress(
        SpinnerColumn(style="#38bdf8"),
        TextColumn("[bold white]{task.description}"),
        transient=True,
    ) as progress:
        task = progress.add_task("Applicazione ottimizzazioni FPS...", total=None)

        for target in selected_launchers:
            for opt_file in target["options_files"]:
                if opt_file not in processed_files:
                    optimize_options_txt(opt_file)
                    processed_files.add(opt_file)
                    summary.append(
                        f"[#34d399]●[/#34d399] [bold white]{target['name']}[/bold white] → [dim]{opt_file.parent.name}/options.txt[/dim] [dim #8fa3d9](backup .bak)[/dim #8fa3d9]"
                    )

            if not target["options_files"]:
                summary.append(
                    f"[#fbbf24]▲[/#fbbf24] [bold white]{target['name']}[/bold white] → Nessun options.txt trovato (apri il gioco almeno una volta)"
                )

            if "Ufficiale" in target["name"]:
                if optimize_official_jvm(target["path"]):
                    summary.append(
                        "[#34d399]●[/#34d399] [bold white]JVM Args[/bold white] → Flag G1GC ottimizzati iniettati"
                    )

        if apply_win_tweaks:
            progress.update(task, description="Applicazione tweak Windows...")
            for act in optimize_windows_gaming():
                summary.append(f"[#34d399]●[/#34d399] [bold white]{act}[/bold white]")

    elapsed = time.perf_counter() - start_time
    summary.append(f"\n[dim]Tempo totale di esecuzione: {elapsed:.2f}s[/dim]")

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