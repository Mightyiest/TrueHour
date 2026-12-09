# True Hours v4.2.0-beta.1

> **A lightweight, privacy-first desktop time tracker with a modern Fluent Design UI, supporting Windows & macOS.**

True Hours automatically monitors your active window to track productivity, calculate earnings based on hourly rates, and generate detailed session reports. It features crash recovery, auto-exclusion of system apps, customizable external HTML templates, offline app icon extraction, and flexible export options (TXT, HTML).

![License](https://img.shields.io/badge/license-PolyForm%20Noncommercial%201.0.0-0078D4.svg)
![Platform](https://img.shields.io/badge/platform-Windows%20%7C%20macOS-0078D4?logo=windows)
![Python](https://img.shields.io/badge/python-3.9+-3776AB?logo=python)

---

## ✨ Features

| | Feature | Description |
|---|---|---|
| ☁️ | **Google Drive Sync** | Unified multi-profile `.truehour` cloud backup & 1-click restore via OAuth 2.0 PKCE, automatic background sync, 200-revision auto-rotation, anti-overwrite safety gate, and portable account-derived Fernet encryption. |
| 💾 | **SQLite WAL Backups** | Online SQLite WAL backup snapshots (`sqlite3.Connection.backup()`) with safe profile restoration and stale `-wal`/`-shm` cleanup. |
| 🕒 | **Time Tracking** | Detects the foreground app and logs usage with second-level precision. Features retroactive idle deduction and session merging. |
| 📊 | **Analytics Dashboard** | Interactive PyQt6 donut & bar charts with live and historical category breakdowns. |
| 📄 | **HTML Templates** | Editable invoice, receipt, and session report templates in `templates/` — easy to customize externally. |
| 🩺 | **Self-Healing Templates** | Missing template files are auto-regenerated at runtime, preventing crashes. |
| 🧾 | **Invoice Builder** | Dynamic invoicing with multi-email chip inputs, manual additional fees/payments, bank transfer details, QR codes, and A4 PDF printing. |
| 💰 | **Earnings Calculator** | Set an hourly rate and watch earnings accumulate live during active sessions. |
| 🛡️ | **Smart Exclusions** | Auto-ignores system processes, manually exclude apps, and automatically ignores TrueHour itself via PID matching. |
| 🔒 | **Anti-Tamper Security** | Monotonic clock protection, NTP validation, SHA-256 hash chaining, PBKDF2-HMAC-SHA256 Fernet encryption, and 128-bit local web server token authentication. |
| 🔄 | **Crash Recovery** | Unexpected closures are auto-saved to an `autosave` folder for later recovery. |
| 📤 | **Export Options** | Export to TXT, HTML Invoice, HTML Paid Receipt, or HTML Session Report. |
| 🎨 | **Modern UI** | Three selectable Fluent-inspired themes (Light, Modern Dark, Classic Dark), built with PyQt6. |
---

## 📸 Screenshots
<div align="center">
  <strong>True Hours Interface</strong><br>
  <em>Main Tracker, Session Report, and Dashboard</em><br><br>
<img width="2560" height="1440" alt="rue Hours Full Window Interface" src="https://github.com/user-attachments/assets/0f0a8ea7-d378-477d-a657-f4dd9186c6fb" />

  
  <br><br><br>

  <strong>Generated Invoice</strong><br>
  <em>Professional HTML invoice output</em><br><br>

<img width="2558" height="1265" alt="True Hours HTML Invoice" src="https://github.com/user-attachments/assets/e2c67753-2e22-45a4-ae67-4033d66de6ad" />
</div>




---

## 🚀 Installation & Usage

### Option 1: Run from Source (Recommended for Developers)

1.  **Clone the Repository:**
    ```bash
    git clone https://github.com/Mightyiest/TrueHour.git
    cd TrueHour
    ```

2.  **Install Dependencies (Python 3.9+):**
    `requirements.txt` automatically installs platform-specific packages (`pywin32` on Windows; `pyobjc-framework-Cocoa` and `pyobjc-framework-Quartz` on macOS) along with `PyQt6`, `psutil`, `cryptography`, `certifi`, and Google Drive OAuth dependencies.

    *   **Windows:**
        ```bash
        pip install -r requirements.txt
        ```
    *   **macOS (Intel & Apple Silicon — use a virtual environment for Homebrew/PEP 668 compatibility):**
        ```bash
        python3 -m venv .venv
        source .venv/bin/activate
        pip install -r requirements.txt
        ```

3.  **Run the Application:**
    *   **Windows:** Use the batch file `run.bat` or run:
        ```bash
        python app.py
        ```
    *   **macOS:** Run the shell launcher script `./run.sh` (automatically detects `.venv` and Python 3.9+):
        ```bash
        ./run.sh
        ```
        *(Zero macOS TCC permissions — no Accessibility, Screen Recording, or Automation prompts — are required for core foreground app tracking and idle detection.)*

### Option 2: Build Standalone Executable (.exe or .app)

If you want to package a standalone binary that runs without requiring Python to be installed:

1.  **Windows (`.exe`):**
    Install dependencies (`pip install -r requirements.txt`), then double-click `build_official.bat` (`--onefile`) or `build_official_onedir.bat` (`--onedir` for instant startup without extraction overhead).

2.  **macOS (`.app` Bundle & `.dmg` Installer — Intel & Apple Silicon):**
    *   **Pre-Built Installer (Recommended for End Users):** Download the `.dmg` matching your Mac from **GitHub Releases** or **GitHub Actions** (`x86_64` for older Intel Macs, `arm64` for Apple Silicon M1/M2/M3/M4 Macs), drag `TrueHour` to `Applications`, and follow the one-time Gatekeeper step inside `How to Open TrueHour.txt` (no Terminal required — **Right-click → Open** on macOS 12–14, or **System Settings → Privacy & Security → Open Anyway** on macOS 15+).
    *   **Build Locally from Source:** Run `./build_onedir.sh` (add `--dmg` to also create a `.dmg` and portable `.zip`, or run `./build.sh` which delegates to `build_onedir.sh`):
    ```bash
    ./build_onedir.sh --dmg
    ```
    *(This creates an isolated `.venv-build` virtual environment safe for Homebrew Python/PEP 668, installs `requirements.txt`, generates `icon.icns` from `docs/logo.png`, bundles `templates/`, `icon.ico`, and `certifi` certificates via `TrueHour.spec`, ad-hoc signs `./TrueHour.app`, and packages a drag-and-drop `.dmg` + portable `.zip` into `release-artifacts/`.)*

    *Tip for transferred/unsigned macOS builds (if preferred over System Settings):*
    ```bash
    xattr -cr TrueHour.app
    ```

---

## 📂 Project Structure

```text
TrueHour/
├── icon.ico                   # Application Icon
├── app.py                     # Main UI Entry Point (PyQt6)
├── tracker.py                 # Core Logic: Polling loop, state management, crash recovery
├── report.py                  # Data formatting, export utilities (TXT/HTML/Invoice)
├── appinfo.py                 # Windows/macOS wrappers: Foreground window & icon extraction
├── config.py                  # Configuration helpers: Data directory & settings management
├── crypto.py                  # PBKDF2-HMAC-SHA256 & Fernet encryption utilities
├── drive_sync.py              # Google Drive OAuth 2.0 PKCE & revision-managed cloud sync
├── secure_time.py             # Anti-tamper security: Monotonic clocks, hash chaining, NTP sync
├── theme.py                   # Theme engine (Light, Modern Dark, Classic Dark) & QSS cache
├── version.py                 # Single source of truth for version & build metadata
├── core/                      # Backup manager, update checker, reporting & local web server
├── database/                  # SQLite WAL schema & database session helpers
├── dialogs/                   # Modular PyQt6 dialogs (settings, dashboard, reports, sessions)
├── widgets/                   # Reusable PyQt6 UI widgets & header bar
├── workers/                   # Background QThread workers (reports, Drive sync)
├── utils/                     # Icon & platform helper utilities
├── templates/                 # Editable A4 HTML templates (invoices, receipts, reports, goals)
├── tests/                     # Automated pytest & unittest test suite
├── docs/                      # GitHub Pages landing site (docs/index.html)
├── run.bat / run.sh           # Windows / macOS launcher scripts
├── build_official.bat         # Windows PyInstaller --onefile build script
├── build_official_onedir.bat  # Windows PyInstaller --onedir build script
├── build.sh / build_onedir.sh # macOS PyInstaller .app build scripts
├── TrueHour.spec              # PyInstaller macOS .app bundle specification
├── requirements.txt           # Python dependencies (Python 3.9+)
├── CHANGELOG.md               # Full release history
├── SECURITY_FEATURES.md       # Detailed documentation of anti-tamper protections
└── README.md                  # This file
```

---

## ⚙️ Configuration & Customization

True Hours stores user data in the platform's local app data directory:
*   **Windows:** `%LOCALAPPDATA%\TrueHour` (or `~\TrueHour` if env var is missing).
*   **macOS:** `~/Library/Application Support/TrueHour` (automatically preserves legacy `~/TrueHour` if already populated).

### 1. Auto-Excluded Apps
True Hours comes with a default list of system apps to ignore on Windows (e.g., `explorer.exe`, `svchost.exe`) and macOS (e.g., `Finder`, `Dock`, `loginwindow`, `ScreenSaverEngine`). You can customize this list. Additionally, TrueHour automatically ignores its own window using real-time PID detection, ensuring your tracking sessions aren't interrupted when you open the app to check your progress.

1.  Open **Settings** in the app.
2.  Click **"Edit Auto-Exclusions"**.
3.  This opens `auto_excluded_apps.txt`.
4.  Add or remove app names (one per line; `.exe` and `.app` suffixes are normalized automatically). Lines starting with `#` are comments.
5.  Click **"Reload"** in Settings to apply changes immediately without restarting.

### 2. Name Overrides
If an app displays a confusing technical name (e.g., `chrome.exe` instead of `Google Chrome`), you can force a friendly name.

1.  Open **Settings**.
2.  Click **"Edit Name Overrides"**.
3.  Format: `exename=Friendly Name`
    ```text
    chrome=Google Chrome
    code=VS Code
    ```

### 3. Billing Settings
Set your currency and hourly rate in the **Settings** menu.
*   **Currency Symbol:** Choose from USD, EUR, GBP, JPY, etc.
*   **Hourly Rate:** Enter your rate (e.g., `50.00`).
*   *Note:* Earnings are calculated based on **Counted Work Time** only (excluded apps do not earn money).

### 4. Custom HTML Templates (A4 Layouts)
True Hours allows you to fully customize how client invoices and session reports look when printed to PDF or exported.
1.  Open the `templates/` folder in the True Hours root directory.
2.  Open **`invoice.html`** or **`report_template.html`** in a code/text editor (e.g., VS Code).
3.  Modify the styling (CSS), fonts, layout structures, and text as you like.
4.  Keep placeholders in place (e.g., `{{BUSINESS_NAME}}`, `{{ITEMS}}`, `{{TIMELINE_ITEMS}}`) so the application can dynamically populate your tracking details.
5.  *Self-Healing:* If you ever make a mistake or break a file, simply delete the file or the `templates/` directory, and True Hours will instantly recreate a fresh default copy at runtime.

---

## 📊 Understanding the Data

### Session States
*   **Total Session Time:** The entire duration from Start to Stop/Pause.
*   **Counted Work Time:** Time spent in apps that are **not** excluded. This is the basis for earnings calculations.
*   **Excluded Apps:** Apps you have manually or automatically marked as "non-work." They appear in the report but are marked `[EXCLUDED]` and do not contribute to earnings.

### File Storage
*   **`sessions/`**: Contains manually saved session reports (`.json`).
*   **`autosave/`**: Contains automatic backups every 10 seconds (configurable) and crash recoveries.
*   *Files prefixed with `auto_`: Regular backups.
*   *Files prefixed with `recovery_`: Sessions recovered after a crash.

---

## 🛠️ Developer Guide

### Key Modules

#### `tracker.py`
The heart of the application.
*   **`AppTracker` Class:** Manages the polling thread.
*   **`_poll_loop()`:** Runs every 1 second (default). Checks `get_foreground_app_info()`.
*   **Crash Recovery:** Uses `active_session.json` to store state. If the app restarts and finds this file, it offers to recover the session.

#### `appinfo.py`
Handles Windows-specific interactions.
*   **`get_foreground_app_info()`:** Uses `win32gui` and `psutil` to find the active window's PID and executable path.
*   **`resolve_name()`:** Tries to get the "File Description" from the EXE version info for a friendly name. Falls back to overrides or filename.
*   **`get_icon_image()`:** Extracts the small icon from the EXE using `win32gui.ExtractIconEx` and converts it to a PIL Image for PyQt6.

#### `report.py`
Handles data serialization.
*   **`build_report_data()`:** Aggregates raw tracker data into a structured dictionary.
*   **`export_txt()`:** Generates a clean text file summary of the session.
*   **`save_to_autosave()`:** Atomic write to prevent corruption during crashes.

### Adding New Features

1.  **New Export Format:** Add a function in `report.py` (e.g., `export_pdf`) and call it from `app.py`'s `_export` method.
2.  **Themes & Styling:** UI themes (`Light`, `Modern Dark`, and `Classic Dark`) and cached QSS stylesheets are managed centrally in `theme.py` rather than hardcoded in `app.py`.

---

## ❓ FAQ

**Q: Why is my timer not updating?**

A: Ensure the app has permission to run in the background. Some "Game Modes" or aggressive power savers may pause Python scripts.

**Q: How do I stop tracking specific games or social media?**

A: Click the **"+ Exclude App"** button in the main UI while the app is running, or add the `.exe` name to `auto_excluded_apps.txt`.

**Q: Where are my saved sessions?**

A: Click the **📂 (Folder)** icon in the top right header to open the Session Manager. You can also open the folder directly via Settings.

**Q: Does this send data online?**

A: **No.** TrueHour is a 100% offline-first application with **zero telemetry tracking**. No analytics, usage events, window titles, keystrokes, or personal data are ever sent online. All tracking data remains exclusively on your local machine.

**Q: Was AI Used in this Project?**

A: **Yes** Gemini <3 , Claude <3 , Deepseek <3 , QWEN <3 Thank you so much!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!


---

## 📅 Changelog

See [CHANGELOG.md](CHANGELOG.md) for the full release notes.

### v4.2.0-beta.1 (2026.10.10)
- **Google Drive 200-Revision Auto-Rotation & Multi-Profile Sync**: Automated revision unpinning/pruning to prevent `keptRevisionsLimitExceeded` errors, unified multi-profile `.truehour` cloud backup, and an anti-overwrite safety gate.
- **SQLite WAL Online Backup & Portable Encryption**: Switched database backups to `sqlite3.Connection.backup()` with stale `-wal`/`-shm` cleanup on restore, plus portable account-derived PBKDF2 Fernet encryption for banking details.
- **Security, Stability & 40 Audit Fixes**: Hardened PyQt6 worker thread teardown and modal hierarchy, fixed Windows `0xC0000005` widget teardown crashes, verified forward clock jumps against NTP, and expanded the test suite to 142 passing tests.

### v4.1.0-beta.1 (2026.08.25)
- **Multi-Trigger Automatic Google Drive Cloud Sync**: Automatic `.truehour` cloud sync on session save, every 30 minutes, 6 seconds after startup, and before application exit, with cross-profile OAuth 2.0 credential discovery.

### v4.0.0-beta.4 (2026.08.02)
- **Codebase Modularization & 100% Telemetry Purge**: Reduced `app.py` by 40% into modular `dialogs/`, `widgets/`, and `utils/` packages, removed PostHog analytics completely, and added 128-bit secret token protection to the local web server.

### v4.0.0-beta.1 (2026.07.30)
- **Google Drive Cloud Sync, Session Merging & Bank Transfer Invoices**: Added OAuth 2.0 PKCE Drive backup/restore, multi-session merging, manual additional invoice fees/payments, and chronological session sorting.

### v3.3.3-beta.2 (2026.07.04)
- **Lazy-Loaded Module Imports**: Relocated heavy package imports (such as cryptography, Pillow, and psutil) from module-level declarations to dynamic on-demand imports. This optimizes memory allocation and accelerates application initialization.
- **Asynchronous Web Server Deferral**: Delayed the instantiation and startup of the goals WebServerManager by 4 seconds using a single-shot timer. This prevents blocking during the main window rendering phase and prevents premature loading of http.server standard libraries.
- **PyInstaller Exclusions**: Added explicit exclusions to PyInstaller configuration files for unused testing and developer packages (pytest, unittest, tkinter, pydoc, setuptools, pip, distutils), decreasing portable binary file sizes.
- **Executable PATH Checks in Build Scripts**: Integrated where checks for the pyinstaller executable in build scripts to prevent command-not-found printouts and gracefully fallback to python -O -m PyInstaller bytecode-optimized compilation.
- **One-Directory Distribution Option**: Introduced build scripts specifically targeting `--onedir` output to eliminate Windows extraction overheads for users seeking instant startup behavior.

### v3.3.2 (2026.06.22)
- **Three-Theme UI & Stylesheet Caching**: Upgraded the interface to support three selectable themes ("Light", "Modern Dark", "Classic Dark") via a dropdown selector in the Settings dialog, with caching of QSS stylesheets and optimized theme application.
- **Encrypted Profile Backups**: Added password-protected encrypted backup support for settings and banking details, utilizing PBKDF2HMAC (100,000 iterations) for secure password key derivation while maintaining compatibility for legacy backups.
- **Asynchronous Startup Optimization**: Deferred heavy startup tasks, including database initialization and auto-exclusions loading, and added non-blocking incremental icon loading to eliminate UI freezes on application launch.
- **Unit Test Coverage & Refactoring**: Converted cryptography tests to standard `unittest.TestCase` and added tests specifically verifying PBKDF2 and SHA-256 legacy fallback validation.

### v3.3.1 (2026.06.18)
- **App-Specific Distraction Auto-Pause**: Automatically pauses tracking when switching to a designated distracting application (e.g. Chrome, games, Spotify) and auto-resumes when returning to a productive task.
- **App List Context Menu**: Right-click any application in the live tracking list to quickly mark or unmark it as distracting.
- **Manage Distraction Apps**: Added a dedicated checklist dialog in Settings to manage, search, and manually add custom application executables.
- **Dynamic Build Naming**: Updated the unofficial build script to query both version and build number from `version.py` and programmatically construct the output filename at compile time.

### v3.3.0 (2026.06.16)
- **Priority Counted Time View**: Swapped the primary display elements: the big main UI clock now displays the productive **Counted Work Time** (`00:00:00`), while the bottom footer displays the overall **Total Session Time** (`Xh XXm XXs`).
- **Retroactive Idle Deduction**: Integrated smart idle auto-pause math. The moment the idle threshold (e.g. 2 minutes) is reached, the inactive period is retroactively deducted from both the active foreground application's tracked time and the overall session duration.
- **Process-Level Self-Exclusion**: Implemented native self-exclusion. TrueHour now detects its own Process ID (PID) on both Windows and macOS and automatically marks itself as ignored, allowing you to open the tracker to check stats without interrupting your active tracking.

---

## 📄 License

This project is licensed under the **PolyForm Noncommercial License 1.0.0**.

You are free to:
*   **Use, modify, and distribute** the software for personal, research, academic, or other private non-commercial requirements.

Under the following terms:
*   **NonCommercial** — You may not make any commercial use of the software. Commercial use is any use of the software by a business or for business purposes, or as part of a commercial service, or in any way that is intended for or directed toward commercial advantage or monetary compensation.
*   **Commercial Permission** — Custom commercial licensing or custom permission is available for businesses, sales, or partnerships by contacting the licensor.

See the [LICENSE](LICENSE.md) file for the full legal text.

---

## 🙏 Acknowledgments

*   Built with **Python** and **PyQt6**.
*   Icon extraction powered by **pywin32** and **Pillow**.
*   Process monitoring via **psutil**.
*   Vectors and icons by <a href="https://dribbble.com/saeedworks?ref=svgrepo.com" target="_blank">Saeedworks</a> in CC Attribution License via <a href="https://www.svgrepo.com/" target="_blank">SVG Repo</a>. We thank him very much for his amazing work!

### Special Thanks

We would like to express our heartfelt gratitude to the following AI assistants and teams who contributed to this project:

*   **Alibaba QWEN Coder Agentic** - For exceptional coding assistance and guidance.
*   **Google Antigravity Team** - For their innovative support and insights.
*   **Claude AI** - For valuable contributions and problem-solving expertise.

Thank you all for making True Hours possible! ❤️
