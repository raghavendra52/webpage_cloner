# Website Cloner

A simple local web app to clone a website (HTML/CSS/JS/assets) to a folder and view it on localhost. Includes light/dark mode and a minimal UI.

## Requirements
- Python 3.9+
- Windows/macOS/Linux

## Setup
```bash
python -m venv .venv
. .venv/Scripts/activate  # Windows PowerShell or Git Bash
pip install -r requirements.txt
python app.py
```
Open `http://127.0.0.1:5000` in your browser.

## Usage
- Paste a website URL.
- Optionally pick an output folder (or leave blank to use `./downloads/<host>`).
- Click Clone. After completion, click "Open Localhost" to browse the cloned files.

## Notes
- Only same-origin pages are crawled; default max pages is 200 (configurable).
- URLs are rewritten to relative local paths; CSS assets referenced via `url(...)` are also downloaded.
- Some dynamic sites (client-rendered apps, authenticated content, server-side APIs) may not fully clone.
- Use responsibly. Respect website terms of service. # webpage_cloner
