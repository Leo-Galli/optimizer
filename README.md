<div align="center">

<a href="https://github.com/Leo-Galli/optimizer"><img src="https://capsule-render.vercel.app/api?type=waving&height=200&color=0:0b0d12,55:161b2b,100:2f3d63&text=Optimizer&fontColor=e6e9f2&fontSize=64&fontAlignY=45&animation=twinkling" alt="Optimizer" width="100%" /></a>

<img src="https://readme-typing-svg.demolab.com?font=IBM+Plex+Mono&weight=500&size=16&color=8FA3D9¢er=true&vCenter=true&width=560&height=34&duration=2800&pause=1200&lines=Max+Hz.+Max+FPS.+Zero+Bloat.;Native+Win32+monitor+refresh+rate+maxer;Auto-detects+your+Minecraft+launcher;Built+for+pure+performance+by+LeoGalli" alt="Max Hz. Max FPS. Zero Bloat." />

<p>
  <a href="https://github.com/Leo-Galli/optimizer/blob/main/optimizer.py"><img src="https://skillicons.dev/icons?i=py&theme=dark" width="44" height="44" alt="Python" /></a> 
  <a href="https://github.com/Leo-Galli/optimizer/releases/latest"><img src="https://skillicons.dev/icons?i=windows&theme=dark" width="44" height="44" alt="Windows" /></a> 
  <a href="https://github.com/Leo-Galli/optimizer"><img src="https://skillicons.dev/icons?i=powershell&theme=dark" width="44" height="44" alt="PowerShell" /></a> 
  <a href="https://github.com/Leo-Galli/optimizer/actions"><img src="https://skillicons.dev/icons?i=githubactions&theme=dark" width="44" height="44" alt="GitHub Actions" /></a> 
  <a href="https://github.com/Leo-Galli/optimizer"><img src="https://skillicons.dev/icons?i=github&theme=dark" width="44" height="44" alt="GitHub" /></a>
</p>

</div>

<br/>

Optimizer is a lightweight, open source Windows CLI/TUI tool by **LeoGalli** designed to instantly max out the refresh rate (Hz) of every connected monitor and boost Minecraft FPS to the limit. Zero bloat, instant startup, universal launcher detection, and automatic config backups.

<img src="https://capsule-render.vercel.app/api?type=rect&height=3&color=0:0b0d12,35:8fa3d9,70:c9a227,100:0b0d12" width="100%" alt="" />

<br/>

<p align="center"><img src="https://readme-typing-svg.demolab.com?font=IBM+Plex+Mono&weight=700&size=18&color=8FA3D9¢er=true&vCenter=true&width=420&height=40&duration=1&pause=1000000&letterSpacing=6px&lines=QUICK+START" alt="Quick Start" /></p>

Run directly from **PowerShell** with a single command:

**Option 1 — Direct EXE (No Python required)**
```powershell
irm [https://github.com/Leo-Galli/optimizer/releases/latest/download/optimizer.exe](https://github.com/Leo-Galli/optimizer/releases/latest/download/optimizer.exe) -OutFile $env:TEMP\optimizer.exe; &$env:TEMP\optimizer.exe

```

**Option 2 — Direct Python Script**

```powershell
irm [https://raw.githubusercontent.com/Leo-Galli/optimizer/main/optimizer.py](https://raw.githubusercontent.com/Leo-Galli/optimizer/main/optimizer.py) -OutFile $env:TEMP\optimizer.py; pip install -q rich; python$env:TEMP\optimizer.py

```



| Module | Role |
| --- | --- |
| `Display Engine` | Uses native Win32 APIs (`ctypes`) to set every active monitor to its maximum supported Hz at current resolution |
| `Universal Scanner` | Auto-detects Official, Lunar, OneClient, Modrinth, Feather/Dawn, Badlion, Prism, CurseForge, LabyMod, MultiMC, ATLauncher, GDLauncher, SKlauncher, TLauncher, Salwyrr + Custom Path |
| `FPS Preset` | Optimizes `options.txt` (V-Sync Off, Unlimited FPS, Fast Graphics, Minimal Particles, No Entity Shadows) |
| `JVM Injector` | Injects tuned G1GC / Aikar-style garbage collection flags into Official Launcher profiles |
| `System Tweaks` | Enables High Performance power plan and disables Xbox Game DVR & AppCapture to reduce input lag |
| `Auto Backup` | Saves a `.bak` copy of every modified `options.txt` before applying changes |



* Instant execution: single dependency (`rich`) and native Win32 bindings
* Safe by design: automatic `options.txt.bak` backup before any edit
* Zero background processes: runs, optimizes, and exits cleanly
* Transparent and auditable: 100% open source Python code
* Automated builds: standalone `.exe` compiled via GitHub Actions




<sub>*Maximum refresh rate, maximum frames, zero compromises — by LeoGalli.*</sub>

## License

This project is licensed under the MIT License. See the `LICENSE` file for details.
