# Expense Tracker — Setup Guide

Step-by-step commands to get the project running locally.

## Prerequisites

- **Python 3.10 or newer.** Check with:

  ```bash
  python --version
  ```

  > **Windows note:** use `python` (or `py`), not `python3`. On Windows, `python3`
  > usually opens a Microsoft Store placeholder and fails with
  > *"Python was not found"*. On macOS/Linux, use `python3` wherever this guide
  > says `python` for creating the venv.

---

## Step 1 — Go to the project folder

```bash
cd C:\ClaudeCode\expense-tracker
```

(Use the path where you cloned or copied the project.)

## Step 2 — Create a virtual environment

Do this once. It creates a `venv/` folder that keeps the project's packages separate from your global Python.

| OS / shell      | Command                    |
| --------------- | -------------------------- |
| Windows         | `python -m venv venv`      |
| macOS / Linux   | `python3 -m venv venv`     |

## Step 3 — Activate the virtual environment

Do this **every time you open a new terminal**. When it works, your prompt starts with `(venv)`.

| OS / shell            | Command                          |
| --------------------- | -------------------------------- |
| Windows — PowerShell  | `.\venv\Scripts\Activate.ps1`    |
| Windows — Git Bash    | `source venv/Scripts/activate`   |
| Windows — cmd.exe     | `venv\Scripts\activate.bat`      |
| macOS / Linux         | `source venv/bin/activate`       |

> On Windows the activate script is in `venv\Scripts`, **not** `venv/bin`.

If PowerShell says *"running scripts is disabled on this system"*, run this once and then activate again:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

## Step 4 — Install the dependencies

With the venv active:

```bash
pip install -r requirements.txt
```

This installs Flask, Werkzeug, pytest and pytest-flask. The file is named
`requirements.txt`, with an **s**.

## Step 5 — Run the app

```bash
python app.py
```

You should see output like:

```
 * Running on http://127.0.0.1:5001
 * Debugger is active!
```

## Step 6 — Open it in your browser

Go to **http://127.0.0.1:5001**

| Page     | URL                               |
| -------- | --------------------------------- |
| Landing  | http://127.0.0.1:5001/            |
| Register | http://127.0.0.1:5001/register    |
| Login    | http://127.0.0.1:5001/login       |

The app runs in debug mode, so it reloads when you save a file.

## Step 7 — Stop the server

Press **Ctrl + C** in the terminal where the app is running.

## Step 8 — Deactivate the virtual environment (optional)

```bash
deactivate
```

---

## Running tests

With the venv active:

```bash
pytest
```

---

## Quick reference (Windows, PowerShell)

```powershell
cd C:\ClaudeCode\expense-tracker
python -m venv venv                  # first time only
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt      # first time, or after requirements change
python app.py
```

## Quick reference (macOS / Linux)

```bash
cd path/to/expense-tracker
python3 -m venv venv                 # first time only
source venv/bin/activate
pip install -r requirements.txt      # first time, or after requirements change
python app.py
```

---

## Troubleshooting

| Error | Cause | Fix |
| ----- | ----- | --- |
| `Python was not found; run without arguments to install from the Microsoft Store` | `python3` is a Store placeholder on Windows | Use `python` or `py` instead |
| `venv/bin/activate: No such file or directory` | On Windows the folder is `Scripts`, not `bin` | `source venv/Scripts/activate` (Git Bash) or `.\venv\Scripts\Activate.ps1` (PowerShell) |
| `Could not open requirements file: ... 'requirement.txt'` | Typo in the file name | `pip install -r requirements.txt` |
| `ModuleNotFoundError: No module named 'flask'` | venv isn't active, so global Python is running | Activate the venv (Step 3), then run again. Or run without activating: `venv\Scripts\python app.py` |
| `running scripts is disabled on this system` (PowerShell) | PowerShell execution policy | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` |
| `Address already in use` / port 5001 busy | Another copy of the app is already running | Stop the other one with Ctrl + C, or close its terminal |

**Tip:** to check which Python is running, use `where python` (cmd/PowerShell) or `which python` (Git Bash/macOS/Linux). With the venv active, the path should point inside the `venv` folder.
