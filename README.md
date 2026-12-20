# MSEDCL Bill Extractor (SolarGrid Bill Ops)

Extracts meter readings, billing amounts, tariff slabs, payment history, and solar/banking details from MSEDCL electricity bill PDFs (Type 1 Marathi & Type 2 English, auto-detected), stores bills persistently with de-duplication, and builds a formatted multi-sheet Excel workbook.

Includes **SolarGrid Bill Ops**, a modern desktop & web UI built with **Vite**, **Apache ECharts**, **Inter**, and **Lucide** icons—plus one-click packaging into a standalone executable (`dist/SolarGridBillOps` / `dist\SolarGridBillOps.exe`).

---

## Prerequisites

- **Python 3.10+** (for backend extraction & CLI)
- **Node.js 20+ / npm** (only needed when developing the UI or building the executable from source)
- **Git**

Check your installed versions:

```powershell
python --version
node --version
git --version
```

---

## 1. Clone from GitHub

```powershell
git clone <your-github-repo-url>
cd BillExtractor
```

---

## 2. Set Up the Python Virtual Environment

> Do **not** copy the `venv/` folder directly between machines — create a fresh virtual environment and install dependencies from `requirements.txt`.

### Windows (PowerShell)

```powershell
# Create virtual environment
python -m venv venv

# Activate it (if blocked by execution policy, run the second command or use cmd)
.\venv\Scripts\Activate.ps1

# Upgrade pip and install dependencies
python -m pip install --upgrade pip
pip install -r requirements.txt
```

If PowerShell blocks `Activate.ps1`, either run:

```powershell
Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned
```

or use the virtual environment's executables directly without activating:

```powershell
.\venv\Scripts\python.exe -m pip install -r requirements.txt
```

### Windows (Command Prompt / cmd.exe)

```cmd
python -m venv venv
venv\Scripts\activate.bat
pip install -r requirements.txt
```

### macOS / Linux

```bash
python3 -m venv venv
source venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

---

## 3. Verify the Installation

Check that required packages (`pymupdf` and `openpyxl`) are installed:

```powershell
.\venv\Scripts\python.exe -c "import pymupdf, openpyxl; print('PyMuPDF:', pymupdf.__version__, '| openpyxl:', openpyxl.__version__)"
```

Run the sample extraction / tests (if sample PDFs are present in `samples/`):

```powershell
.\venv\Scripts\python.exe main.py --help
```

---

## 4. Usage

### Option A: Desktop UI — SolarGrid Bill Ops (Recommended)

```bash
# Optional: install pywebview for native desktop window mode (otherwise opens in browser)
pip install pywebview

# Install UI dependencies (one-time)
cd ui && npm install && npm run build && cd ..

# Launch desktop window (falls back to browser automatically if WebView isn't available)
python app.py

# Or force opening in your browser
python app.py --browser
```

Features included in the UI:
- **Portfolio Overview** — customers, total load (`kW`), solar generation, grid export & offset `%`, sparklines, and **Action Queue** (missing months, reading gaps, meter changes, zero-generation alerts).
- **Interactive Charts (Apache ECharts)** — gradient solar energy & charges charts with PNG export and auto-zoom for 12+ months.
- **Customers & Bills** — sortable multi-customer table (plus Cards view), **Solar Energy Flow** diagram, month-over-month comparison, one-click copy IDs, and plain-English credit-balance / warning explanations.
- **Save As everywhere** — pick where to save every Excel workbook, JSON backup, single-bill JSON, chart PNG, or debug PDF.
- **`Ctrl+K` Command Palette** — quick jump to any customer, bill, view, import, export, or Light/Dark theme.
- **Drag & drop PDFs or entire folders** — duplicates are skipped and revised bills keep their history.

#### UI Development Mode (Instant Hot Reload with Vite)

Run the Python API backend and Vite dev server in two terminals:

```bash
# Terminal 1 — Python backend API
python app.py --no-open --port 8765

# Terminal 2 — Vite HMR dev server (http://127.0.0.1:5173/)
cd ui && npm run dev
```

---

### Option B: Standalone Executable (No Python/Node Required for End Users)

- **Windows:** Copy the project folder to a Windows PC (with Python 3.10+ and Node.js 20+ installed) and double-click **`build_exe.bat`**. This builds `ui\dist` and outputs **`dist\SolarGridBillOps.exe`**.
  - **Using it:** Copy `SolarGridBillOps.exe` into any folder and double-click it—no Python or Node.js required. (If Windows SmartScreen shows *"Windows protected your PC"*, click **More info → Run anyway**.)
  - **Data storage:** Stored in `data\` next to the `.exe` (or `%LOCALAPPDATA%\SolarGridBillOps\data` automatically if placed inside a read-only folder like `C:\Program Files\`).
- **Linux / macOS:** Run `./build.sh` to produce **`dist/SolarGridBillOps`**.
  - **Using it:** Run `chmod +x dist/SolarGridBillOps && ./dist/SolarGridBillOps`.

---

### Option C: CLI — Extract bills & build Excel workbook

```powershell
# Process all PDFs in samples/ and update the Excel workbook in output/
python main.py --excel

# Add one or more specific PDFs (existing stored bills are preserved automatically)
python main.py bill1.pdf bill2.pdf --excel

# Save workbook to a custom directory
python main.py --excel --out my_reports

# Wipe the persistent store (data/bills_store.json) and rebuild from scratch
python main.py --excel --reset
```

Outputs generated in `output/` (by default):
- `bills_YYYY-MM-DD_HHMM.xlsx` — timestamped snapshot
- `bills_latest.xlsx` — always-updated latest copy

### Print / inspect extracted data without Excel

```powershell
# Table report in terminal for all PDFs in samples/
python main.py

# Single PDF report
python main.py path\to\bill.pdf

# Output raw extracted JSON
python main.py path\to\bill.pdf --json

# Debug helpers
python main.py path\to\bill.pdf --debug boxes.pdf
python main.py path\to\bill.pdf --dump 0
```

---

## 5. Moving / Copying Your Environment & Data to Another PC

1. **Dependencies**: Recreate `venv` on the new machine using `pip install -r requirements.txt` (Step 2).
   To export an exact lockfile of installed package versions from the current machine:
   ```powershell
   .\venv\Scripts\pip.exe freeze > requirements-lock.txt
   ```
   And install on the target machine with:
   ```powershell
   pip install -r requirements-lock.txt
   ```
2. **Stored Bill History**: Copy `data/bills_store.json` to the new machine if you want to preserve all previously ingested bills without re-uploading old PDFs.

---

## 6. Project Structure

```text
BillExtractor/
├── app.py                   # SolarGrid Bill Ops backend API & desktop launcher
├── main.py                  # CLI entry point (untouched standalone workflow)
├── SolarGridBillOps.spec    # PyInstaller cross-platform executable spec
├── build.sh                 # One-command Linux/macOS build (Vite + PyInstaller)
├── build_exe.bat            # One-click Windows .exe build (Vite + PyInstaller)
├── requirements.txt         # Python dependencies (pymupdf, openpyxl)
├── ui/                      # Vite frontend (SolarGrid Bill Ops)
│   ├── package.json         # Vite, ECharts, Inter font, Lucide icons
│   ├── vite.config.js       # Dev proxy (/api -> 127.0.0.1:8765) & build config
│   ├── index.html           # App shell
│   └── src/                 # Modular JS/CSS (app, charts, icons, palette, styles)
├── msedcl/                  # Extraction, validation, store, and Excel builder modules
│   ├── store.py             # Persistent JSON store + duplicate/revision handling
│   ├── checks.py            # Cross-bill continuity & missing-month gap checks
│   ├── excel_builder.py     # Multi-sheet Excel workbook generator
│   └── ...                  # PDF parsing & field extraction modules
├── data/
│   └── bills_store.json     # Persistent store (source of truth for Excel rebuilds)
├── output/                  # Optional default folder for CLI/snapshot Excel exports
├── samples/                 # Default folder scanned by CLI when no PDF paths are passed
└── tests/                   # Sample and robustness checks
```
