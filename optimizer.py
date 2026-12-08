#!/usr/bin/env python3
"""
OPTIMIZER by LeoGalli
Max Monitor Refresh Rate (Hz) & Minecraft FPS Optimizer
"""

import ctypes
import json
import os
import shutil
import subprocess
import sys
import time
import winreg
from pathlib import Path

from rich.align import Align
from rich.box import ROUNDED
from rich.console import Console
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.prompt import Confirm, IntPrompt
from rich.table import Table
from rich.text import Text

console = Console()

ASCII_LOGO = r"""
 ,-----. ,------. ,--------.,--.,--.   ,--.,--.,-------.,------.,------.  
'  .-.  '|  .--. ''--.  .--'|  ||   `.'   ||  |`--.   / |  .---'|  .--. ' 
|  | |  ||  '--' |   |  |   |  ||  |'.'|  ||  |  /   /  |  `--, |  '--'.' 
'  '-'  '|  | --'    |  |   |  ||  |   |  ||  | /   `--.|  `---.|  |\  \  
 `-----' `--'        `--'   `--'`--'   `--'`--'`-------'`------'`--' '--' 
"""

# --- WIN32 API STRUCTURES FOR ZERO-OVERHEAD MONITOR HZ MAXING ---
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
    logo_text = Text(ASCII_LOGO.strip("\n"), style="bold cyan")
    subtitle = Text("\nby LeoGalli", style="bold magenta italic")
    header_content = Align.center(Text.assemble(logo_text, subtitle))
    console.print(
        Panel(
            header_content,
            box=ROUNDED,
            border_style="bright_cyan",
            padding=(0, 2),
        )
    )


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

        status = "[green]Già al massimo[/green]"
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
                status = f"[bold bright_green]Aggiornato ({cur_hz}Hz -> {max_hz}Hz)[/bold bright_green]"
            else:
                status = f"[red]Errore Win32 ({res})[/red]"

        results.append(
            {
                "name": device.DeviceName.replace("\\\\.\\", ""),
                "gpu": device.DeviceString,
                "res": f"{cur_w}x{cur_h}",
                "hz": f"{max_hz} Hz",
                "status": status,
            }
        )

    return results


def detect_launchers():
    appdata = Path(os.environ.get("APPDATA", ""))
    localappdata = Path(os.environ.get("LOCALAPPDATA", ""))
    userprofile = Path(os.environ.get("USERPROFILE", ""))

    candidates = [
        ("Minecraft Launcher (Ufficiale)", appdata / ".minecraft"),
        ("Lunar Client", userprofile / ".lunarclient"),
        ("Badlion Client", appdata / "Badlion Client"),
        ("Prism Launcher", appdata / "PrismLauncher" / "instances"),
        ("Modrinth App", appdata / "com.modrinth.theseus" / "profiles"),
        ("Feather Client", appdata / ".feather"),
        ("TLauncher", appdata / ".tlauncher"),
        ("MultiMC", localappdata / "MultiMC" / "instances"),
    ]

    detected = []
    for name, path in candidates:
        if path.exists():
            options_files = []
            if (path / "options.txt").exists():
                options_files.append(path / "options.txt")
            elif name == "Lunar Client" and (appdata / ".minecraft" / "options.txt").exists():
                options_files.append(appdata / ".minecraft" / "options.txt")
            else:
                for p in path.glob("*/.minecraft/options.txt"):
                    options_files.append(p)
                for p in path.glob("*/options.txt"):
                    options_files.append(p)

            detected.append(
                {
                    "name": name,
                    "path": path,
                    "options_files": list(set(options_files)),
                }
            )

    return detected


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
            actions.append("Piano energetico: Prestazioni Elevate attivato")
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
        actions.append("Game DVR & AppCapture: Disattivati")
    except Exception:
        pass

    return actions


def main():
    if os.name != "nt":
        console.print("[bold red]Errore:[/bold red] Questo script è progettato per Windows.")
        sys.exit(1)

    start_time = time.perf_counter()
    render_header()

    with Progress(
        SpinnerColumn(style="cyan"),
        TextColumn("[bold white]{task.description}"),
        transient=True,
    ) as progress:
        progress.add_task("Scansione e ottimizzazione Hz di tutti i monitor...", total=None)
        monitors = optimize_monitors()

    mon_table = Table(
        title="Monitor Rilevati & Refresh Rate",
        box=ROUNDED,
        border_style="cyan",
        expand=True,
    )
    mon_table.add_column("Display", style="bold white")
    mon_table.add_column("GPU", style="dim white")
    mon_table.add_column("Risoluzione", justify="center")
    mon_table.add_column("Hz Max", justify="center", style="bold yellow")
    mon_table.add_column("Stato", justify="right")

    for m in monitors:
        mon_table.add_row(m["name"], m["gpu"], m["res"], m["hz"], m["status"])

    console.print(mon_table)
    console.print()

    launchers = detect_launchers()
    if not launchers:
        console.print(
            Panel(
                "[yellow]Nessun launcher Minecraft rilevato automaticamente.[/yellow]",
                border_style="yellow",
            )
        )
        return

    launcher_table = Table(
        title="Launcher Minecraft Rilevati",
        box=ROUNDED,
        border_style="magenta",
        expand=True,
    )
    launcher_table.add_column("#", style="bold magenta", justify="center", width=4)
    launcher_table.add_column("Launcher", style="bold white")
    launcher_table.add_column("Configurazioni Trovate", justify="center", style="cyan")
    launcher_table.add_column("Percorso", style="dim white")

    for idx, l in enumerate(launchers, 1):
        launcher_table.add_row(
            str(idx),
            l["name"],
            str(len(l["options_files"])),
            str(l["path"]),
        )

    console.print(launcher_table)

    choice = IntPrompt.ask(
        "\n[bold cyan]Seleziona il numero del launcher da ottimizzare[/bold cyan]",
        choices=[str(i) for i in range(1, len(launchers) + 1)],
        default=1,
    )
    selected = launchers[choice - 1]

    apply_win_tweaks = Confirm.ask(
        "[bold cyan]Applicare anche i tweak Windows (Prestazioni Elevate + No GameDVR)?[/bold cyan]",
        default=True,
    )

    console.print()
    summary = []
    with Progress(
        SpinnerColumn(style="magenta"),
        TextColumn("[bold white]{task.description}"),
        transient=True,
    ) as progress:
        task = progress.add_task(f"Ottimizzazione {selected['name']} in corso...", total=None)

        for opt_file in selected["options_files"]:
            optimize_options_txt(opt_file)
            summary.append(
                f"[green]✔[/green] Ottimizzato [bold]{opt_file.parent.name}/options.txt[/bold] (backup creato)"
            )

        if not selected["options_files"]:
            summary.append(
                "[yellow]![/yellow] Nessun file options.txt trovato (avvia il gioco almeno una volta)."
            )

        if "Ufficiale" in selected["name"]:
            if optimize_official_jvm(selected["path"]):
                summary.append(
                    "[green]✔[/green] Flag JVM Aikar/G1GC iniettati in [bold]launcher_profiles.json[/bold]"
                )

        if apply_win_tweaks:
            progress.update(task, description="Applicazione tweak di sistema Windows...")
            for act in optimize_windows_gaming():
                summary.append(f"[green]✔[/green] {act}")

    elapsed = time.perf_counter() - start_time
    console.print(
        Panel(
            "\n".join(summary) + f"\n\n[dim]Completato in {elapsed:.2f}s[/dim]",
            title="[bold bright_green]Ottimizzazione Completata[/bold bright_green]",
            border_style="bright_green",
            box=ROUNDED,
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