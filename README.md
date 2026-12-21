# Bill Studio — MSEDCL Bill Extractor

A local, private desktop application for extracting MSEDCL electricity bill PDFs (Type 1 Marathi & Type 2 English, auto-detected), managing bills across multiple customers, checking meter continuity and missing months, and building formatted multi-sheet Excel workbooks.

Everything runs **100% offline on your computer** — customer PDFs and data never leave your machine.

---

## Features

- **Drag & drop PDF extraction** — drop one or many MSEDCL PDFs anywhere on the window; Type 1 (`CB 6.3.10 EB`, Marathi labels) and Type 2 (`CB 6.2.5 EB`, English labels) are detected automatically.
- **Built for many customers** — searchable Bills and Customers tables (`Ctrl+K`), filters (`Clean`, `Credit`, `Review`, `Has Issues`, `Solar`), and expandable per-customer timelines.
- **Automatic checks & de-duplication** — skips exact duplicate uploads, tracks revised bills, flags meter changes, reading gaps, and missing months, and explains credit-balance bills in plain English.
- **Side-by-side PDF verification** — inspect extracted fields, tables, and the original PDF pages together in a slide-over drawer with copy-to-clipboard values.
- **Configurable folders** — choose your **Bills Folder** (PDF source) and **Excel Export Folder** right from the app using the native OS folder picker (or edit paths manually).
- **Adaptive Light / Dark mode** — follows system appearance by default with a `Light / System / Dark` toggle.
- **Safe local storage** — atomic JSON writes, thread-safe updates, PDF validation (`%PDF-` check + 50 MB limit), and automatic backup before resetting data.

---

## Using the Windows App (For End Users)

No Python, Node.js, or terminal is required.

1. Place **`BillStudio.exe`** in its own empty folder (for example, `Desktop\Bill Studio\`).
2. Double-click **`BillStudio.exe`** to open it.
3. **First launch only:** Because the app is not code-signed, Windows SmartScreen may show a warning. Click **More info → Run anyway**.
4. Drag and drop your MSEDCL PDFs onto the window — or open **Export & Folders** to pick your **Bills Folder** and **Excel Export Folder**.
5. Click **Download .xlsx** or **Open in Excel** anytime to view the latest workbook (`bills_latest.xlsx`).

> All stored data and default folders are created beside `BillStudio.exe` (or in `%LOCALAPPDATA%\MSEDCL Bill Studio\` if the app folder is read-only).

---

## Building `BillStudio.exe` for Windows

### Option A: GitHub Actions *(recommended — no Windows setup needed)*

1. Push this repository to GitHub (private folders like `bills/`, `data/`, and `output/` are already excluded by `.gitignore`).
2. Open the **Actions** tab → **Build Windows App** → click **Run workflow**.  
   *(Pushing a version tag such as `v1.0.0` also triggers the build automatically.)*
3. Once finished, download the **`BillStudio-Windows-exe`** artifact, unzip it, and share **`BillStudio.exe`** (via Google Drive, OneDrive, or a GitHub Release).

### Option B: On a Windows Machine

**Prerequisites:** Python 3.10+ and Node.js 18+

Double-click **`build_windows.bat`**, or run it from a terminal:

```bat
build_windows.bat
```

The standalone executable will be created at:

```text
dist\BillStudio.exe
```

---

## Running from Source (Development)

**Prerequisites:** Python 3.10+ and Node.js 18+

### 1. Set up Python environment

**macOS / Linux:**
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

**Windows (PowerShell):**
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

*(Install `requirements-desktop.txt` instead if you want to run the native `pywebview` window or package with PyInstaller.)*

### 2. Build the React UI

```bash
cd web
npm install
npm run build
cd ..
```

### 3. Run the app

```bash
# Desktop window (falls back to your default browser automatically)
python launcher.py

# Or run the web server directly
python -m uvicorn app.server:app --host 127.0.0.1 --port 8000
```

Then open `http://127.0.0.1:8000`. On Windows, you can also double-click **`Start Bill Studio.bat`**.

**Frontend live-reload (optional):** run the backend on port `8000` and start Vite in a second terminal:

```bash
cd web
npm run dev
```

Open `http://localhost:5173` (API calls proxy automatically to `127.0.0.1:8000`).

---

## CLI Usage

The original command-line interface remains available via `main.py`. By default it scans `bills/` (falling back to `samples/` if `bills/` is empty).

```bash
# Extract all PDFs in bills/ and update output/bills_latest.xlsx
python main.py --excel

# Extract specific PDFs
python main.py bill1.pdf bill2.pdf --excel

# Export workbook to a custom directory
python main.py --excel --out my_reports

# Reset the persistent store and rebuild from scratch
python main.py --excel --reset

# Print table report or JSON without building Excel
python main.py path/to/bill.pdf
python main.py path/to/bill.pdf --json

# Debug helpers
python main.py path/to/bill.pdf --debug boxes.pdf
python main.py path/to/bill.pdf --dump 0
```

---

## Project Structure

```text
BillExtractor/
├── app/
│   └── server.py                  # FastAPI local API & static SPA server
├── web/                           # React + Vite + Tailwind frontend
│   └── src/
│       ├── components/            # Home, Bills, Customers, Export, Inspector
│       └── lib/                   # API client & formatters
├── msedcl/                        # PDF detection, extraction, checks & Excel builder
├── launcher.py                    # Desktop launcher (pywebview + browser fallback)
├── main.py                        # Command-line entry point
├── bill_studio.spec               # PyInstaller configuration
├── build_windows.bat              # One-click Windows .exe build script
├── Start Bill Studio.bat          # Windows shortcut to run from source
├── .github/workflows/
│   └── build-windows.yml          # GitHub Actions Windows .exe builder
├── requirements.txt               # Core + API dependencies
├── requirements-desktop.txt       # Desktop window + PyInstaller dependencies
├── bills/                         # Default PDF source folder (gitignored)
├── data/                          # Local database, settings, uploads & logs (gitignored)
│   ├── bills_store.json
│   ├── settings.json
│   ├── audit_log.json
│   ├── uploads/
│   └── bill_studio.log
└── output/                        # Default Excel export folder (gitignored)
    ├── bills_latest.xlsx
    └── bills_YYYY-MM-DD_HHMM.xlsx
```

---

## Privacy & Troubleshooting

- **Privacy:** `bills/`, `samples/`, `*.pdf`, `data/`, `output/`, and `*.xlsx` are all listed in `.gitignore`, so personal customer bills and extracted reports are never committed to Git.
- **Data backups:** Clicking **Reset All Stored Data** in the app (or if `bills_store.json` is ever corrupted) saves a timestamped backup JSON inside `data/`.
- **Logs:** Desktop launcher diagnostics are written to `data/bill_studio.log`.
- **Custom folder unreachable:** If a configured network/USB export folder is disconnected, Bill Studio preserves your extracted bills in `data/` and shows a clear warning until you choose an accessible folder.
- **Moving to another PC:** Copy `data/bills_store.json` (and optionally `data/settings.json` / `data/uploads/`) to migrate your full history without re-uploading old PDFs.
