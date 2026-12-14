[English](README.md) | [日本語](README.ja.md) | [简体中文](README.zh-CN.md)

# u_URLblock - Commercial Portable Edition

**u_URLblock** is a high-security, lightweight parental control and self-discipline web monitoring application for Windows. Supporting **Google Chrome**, **Microsoft Edge**, and **Mozilla Firefox**, it provides real-time URL inspection, usage time tracking, and instant tab blocking.

Because `u_URLblock` runs entirely inside a self-contained, isolated embedded Python runtime (Embeddable Package), daily operation requires no administrative UAC prompts, modifies no Windows registry keys, and leaves zero footprint on global system environment variables (`PATH`).

---

## 🌟 Key Features

1. **Multi-Browser Real-Time Inspection**:
   - Combines Windows UI Automation with intelligent window-title fallback analysis to accurately detect active tab URLs across **Chrome**, **Edge**, and **Firefox** in real time.
2. **Multi-Layer Access Control**:
   - **Allow List Priority Pass**: Exempts designated study or work domains and URL paths with highest priority.
   - **Absolute Blocklist**: Instantaneously closes tabs attempting to access restricted domains or keywords.
   - **Daily Time Limits & Allowed Time Windows**: Tracks cumulative daily browsing time per domain (e.g., YouTube, Instagram, TikTok) and enforces optional allowed time windows (e.g., `12:00 ~ 13:00`, including overnight spans), immediately closing tabs once the daily limit expires or outside permitted hours.
3. **Smart Silent Launcher**:
   - Launches and cleanly restarts via a native VBScript wrapper (`run.vbs`), completely eliminating command prompt console flashes.
4. **Self-Healing Multi-Process Architecture**:
   - Employs four disguised background watchdog workers (`WinLogonAssist`, `AudioDG_helper`, `FontHost_worker`, `SpoolerSub_helper`) coordinated by named mutexes to resurrect terminated processes within approximately one second.
5. **Modern High-DPI Dashboard & Full GUI Settings Editor**:
   - Features a dark-themed CustomTkinter floating dashboard (`Time Keeper`) and a full GUI `Settings Editor`. Fully High-DPI aware, it hot-reloads saved rules without restarting and requests UAC elevation (Administrator password) only at the exact moment of saving to a write-protected folder.
6. **Encrypted Anti-Tamper Tracking**:
   - Daily usage data (`usage_log.json`) is zlib-compressed, cyclic-XOR encrypted, Base64 encoded, and verified via dual SHA-256 and MD5 signatures—automatically triggering an all-day timeout penalty if manual tampering or deletion is detected.

---

## 💻 Requirements

- **Operating System**: Windows 10 / Windows 11 (64-bit)
- **Supported Browsers**: Google Chrome, Microsoft Edge, Mozilla Firefox
- **Network**: Internet connection required only once during initial `setup.bat` execution (to fetch the official Embeddable Python package and dependencies; operates 100% offline thereafter)

---

## 🚀 Installation & Usage

### 1. Initial Setup (Run Once)
Before running the application for the first time, initialize the self-contained portable environment:
1. Double-click **`setup.bat`** in the project root directory.
2. The script automatically downloads the Windows Embeddable Python runtime, extracts Tkinter GUI components, installs required packages, and generates the protected worker executables inside `bin/`.

### 2. Daily Launching
To start the application for daily monitoring:
1. Double-click **`run.vbs`** in the project root directory.
2. Monitoring starts silently in the background with no console window, and the floating **`Time Keeper`** dashboard appears on screen.

---

## 🛡️ Dual-Account Isolation, Psychological Friction & Task Scheduler Guide

`u_URLblock` is engineered not merely as a software blocklist, but as a physical and psychological intervention system. By combining **Windows Account Privilege Isolation** with **Psychological Friction (Cognitive Effort)**, it breaks impulsive browsing loops on social media and video platforms.

### 1. Recommended Two-Account (Profile) Deployment
Set up two separate Windows user accounts with distinct privileges on your PC so the end-user (or yourself in a moment of weakness) cannot trivially bypass restrictions:

1. **Administrators Account**:
   - Set this account's password to an **extremely long, complex 100-character random password** and seal it somewhere difficult to access (e.g., written on paper in a locked safe, held by a trusted family member, or stored away).
   - Use this account exclusively for initial setup, UAC approval when editing rules, and Windows Task Scheduler registration.
2. **Standard User Account**:
   - Use this restricted **Standard User** profile for all daily work, studying, and web browsing.
   - Standard users lack permission to disable Administrator-created scheduled tasks or terminate elevated system-guard processes.

### 2. Why the "100-Character Password" Psychological Barrier Works
When a daily time limit expires (e.g., 5 minutes of YouTube) and an impulsive dopamine urge strikes, bypassing the restriction requires enduring an exhausting sequence of steps:

1. Log out or switch user accounts away from the daily Standard User profile.
2. Manually type the grueling 100-character Administrator password character-by-character on the Windows login screen without a single typo.
3. Launch an elevated Task Manager to forcefully kill the `u_URLblock` watchdog worker processes and disable scheduled tasks.
4. Switch back to the Standard User profile and reopen the browser.

Imposing **extreme procedural friction** gives the rational brain time to override impulsive dopamine urges, turning self-discipline into an effortless default.

### 3. Administrator Task Scheduler Registration (Automated Persistence)
To ensure monitoring starts automatically at login and cannot be stopped by a Standard User, register `run.vbs` in **Windows Task Scheduler** from the **Administrators** account:

1. **Open Task Scheduler**:
   - Log into the Administrators account, press `Win + R`, type `taskschd.msc`, and press Enter.
2. **Create Task**:
   - Click **Create Task...** in the right-hand Actions panel and name it `u_URLblock_SystemGuard` (or any custom name).
3. **Configure Triggers**:
   - Open the **Triggers** tab, click **New...**, and choose **At log on** (or **At startup**).
4. **Configure Actions**:
   - Open the **Actions** tab, select **Start a program**, and configure:
   - **Program/script**: `wscript.exe`
   - **Add arguments (optional)**: `//NoLogo "C:\path\to\u_URLblock\run.vbs"` *(replace with the actual absolute path to `run.vbs`)*
   - **Start in (optional)**: `C:\path\to\u_URLblock\` *(must be the absolute path to the project root folder)*
5. **Enable Highest Privileges (Critical)**:
   - On the **General** tab, check **Run with highest privileges** so watchdog processes run with administrative protection even inside a Standard User session.

---

## ⚙️ Configuration Rules

Click the **"⚙️ Settings" button** in the bottom-right corner of the dashboard to manage all rules via the GUI `Settings Editor`—no manual JSON editing required. Saved changes hot-reload immediately without restarting the app.

- **Time Limits**: Configure a daily usage limit (`min` / `sec`) per domain, and optionally click **`+ Add Allowed Window`** to restrict access to specific time ranges (`HH:MM ~ HH:MM`, supporting multiple windows and overnight spans such as `22:00 ~ 05:00`). Access outside permitted windows is blocked immediately even if daily time remains.
- **Block List**: Register domains or keywords to block instantaneously at all times.
- **Allow List**: Register specific domains or URL paths that should always be permitted with top priority, even when matching a broader restricted domain.

*Security Note: When NTFS permissions restrict standard users from writing to the application directory, clicking `Save & Exit` automatically invokes a standard Windows UAC prompt for the Administrator password only at save time.*

---

## 🔒 Runtime State & NTFS Security Permissions (`authenticated_users_kakikomi_true`)

During execution, `u_URLblock` automatically creates a runtime directory named **`authenticated_users_kakikomi_true/`** in the project root. This folder serves three essential architectural roles:

1. **Isolated Non-Admin Write Access**:
   - Separates runtime state from core code so standard Windows users (`Authenticated Users`) can record live status and usage logs without UAC prompts during normal browsing.
2. **Encrypted & Anti-Tamper Storage**:
   - Houses `status.txt` and `usage_log.json`. Even with write permissions on this directory, usage records are protected by zlib compression, cyclic XOR, Base64, and dual SHA-256/MD5 checksums; manual edits or deletion immediately trigger an all-day timeout penalty.
3. **Automated Folder Locking & Hiding**:
   - `FolderLocker` maintains a hidden lock file (`system.lock`) to coordinate safe multi-process operation.

### 🔐 Administrator Guide: Setting NTFS Security Permissions
To complete the dual-account fortress, configure NTFS permissions as an Administrator so **standard users cannot modify or delete application files, while retaining write access solely to `authenticated_users_kakikomi_true`**:

#### Method A: Using Command Line / `icacls` (Recommended)
Open an elevated PowerShell or Command Prompt as Administrator and run *(replace paths with your installation directory)*:

```powershell
# 1. Restrict standard users (Authenticated Users) to Read & Execute (RX) across the entire application
icacls "C:\path\to\u_URLblock" /grant:r "Authenticated Users":(RX) /t

# 2. Grant Modify (M) permission ONLY on the runtime log directory
icacls "C:\path\to\u_URLblock\authenticated_users_kakikomi_true" /grant:r "Authenticated Users":(M)
```

#### Method B: Using Windows Explorer GUI
1. Right-click the root `u_URLblock` folder in Explorer ➔ **Properties** ➔ **Security** tab, and limit `Users` (or `Authenticated Users`) to **Read & execute, List folder contents, Read** only *(uncheck Modify and Write)*.
2. Right-click the **`authenticated_users_kakikomi_true`** subfolder ➔ **Properties** ➔ **Security** tab ➔ **Edit...**.
3. Select **`Authenticated Users`** (or `Users`), check **Allow** for **Modify** and **Write**, and click Apply ➔ OK.

This prevents standard users from deleting or altering monitoring scripts while preserving seamless daily time tracking.

---

## ⚠️ Notes & Uninstallation

### Notes / Limitations
- **Foreground vs. Background Blocking Behavior**: When a restricted site is in the active foreground window, `u_URLblock` sends `Ctrl+W` to close only that tab; when detected in a background window, it posts `WM_CLOSE` to close that browser window.
- **Tamper Penalty Behavior**: Manually editing or deleting `authenticated_users_kakikomi_true/usage_log.json` is treated as tampering and immediately marks all time-limited domains as `Time Up` for the rest of the day.
- **Zero System Pollution**: No Windows registry entries, system services, or global environment variables are modified.

### Uninstallation
1. Remove the scheduled task (if registered in Task Scheduler as Administrator) and terminate running background workers or reboot your PC.
2. Delete the `u_URLblock` folder.
3. Your PC remains completely clean with zero registry or system folder residue.

---

## 📁 Directory Structure

```text
u_URLblock/
 ├─ setup.bat              # First-time automated portable environment setup script
 ├─ run.vbs                # Silent background launcher for daily use
 ├─ AGENTS.md              # Project map & coding conventions for maintainers/agents
 ├─ README.md              # English Manual (This file)
 ├─ README.ja.md           # Japanese Manual (日本語)
 ├─ README.zh-CN.md        # Simplified Chinese Manual (简体中文)
 ├─ docs/                  # Architecture, specification, and verification documents
 │   ├─ SPEC.md            # Fact-based functional specification
 │   ├─ DECISIONS.md       # Architectural decisions, Non-Goals & tech debt backlog
 │   └─ VERIFY.md          # Verification & smoke test procedures
 ├─ bin/                   # (Auto-generated) Isolated Embeddable Python runtime
 ├─ authenticated_users_kakikomi_true/ # (Auto-generated) Runtime logs, IPC & encrypted usage state
 └─ core/                  # Core application modules
     ├─ config.json        # (Auto-generated) GUI-managed filtering configuration
     ├─ main.pyw           # Main controller & dashboard launcher
     ├─ monitor.pyw        # Multi-browser real-time URL monitoring engine
     ├─ url_extractor.py   # URL extraction, title inference & domain matching
     ├─ watcher.pyw        # Background process resurrection worker
     ├─ system_guard.pyw   # Master system guard (Mutex)
     ├─ settings_editor.pyw # Full GUI settings editor with UAC save support
     ├─ ui.py              # CustomTkinter High-DPI floating dashboard UI
     ├─ data_manager.py    # Encrypted usage storage & configuration I/O
     └─ win_utils.py       # Windows API helper utilities
```
