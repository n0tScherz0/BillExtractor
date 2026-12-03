# MSEDCL Bill Extractor

Extracts meter readings, billing amounts, tariff slabs, payment history, and solar/banking details from MSEDCL electricity bill PDFs (Type 1 Marathi & Type 2 English, auto-detected), stores bills persistently with de-duplication, and builds a formatted multi-sheet Excel workbook.

---

## Prerequisites

- **Python 3.10+** (developed on Python 3.10.11)
- **Git**

Check your installed versions:

```powershell
python --version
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

All commands below assume you are in the `BillExtractor` directory with `venv` activated (or prefix commands with `.\venv\Scripts\python.exe`).

### Extract bills & build Excel workbook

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
├── main.py                  # CLI entry point
├── requirements.txt         # Python dependencies (pymupdf, openpyxl)
├── msedcl/                  # Extraction, validation, store, and Excel builder modules
│   ├── store.py             # Persistent JSON store + duplicate/revision handling
│   ├── checks.py            # Cross-bill continuity & missing-month gap checks
│   ├── excel_builder.py     # Multi-sheet Excel workbook generator
│   └── ...                  # PDF parsing & field extraction modules
├── data/
│   └── bills_store.json     # Persistent store (source of truth for Excel rebuilds)
├── output/                  # Generated Excel workbooks
├── samples/                 # Default folder scanned when no PDF paths are passed
└── tests/                   # Sample and robustness checks
```
