import os
import threading
from pathlib import Path
from urllib.parse import urlparse
from flask import Flask, render_template, request, jsonify, send_from_directory, abort

from cloner.crawler import clone_site

app = Flask(__name__)

# Global in-memory state of last selected folder to ease serving
last_selected_output_dir: Path | None = None


@app.route("/")
def index():
	return render_template("index.html")


@app.post("/api/select-folder")
def api_select_folder():
	# Best-effort native folder picker using tkinter. Falls back to None if not available.
	try:
		import tkinter as tk
		from tkinter import filedialog
		root = tk.Tk()
		root.withdraw()
		root.attributes('-topmost', True)
		selected_dir = filedialog.askdirectory(title="Select output folder for cloned website")
		root.destroy()
		if selected_dir:
			global last_selected_output_dir
			last_selected_output_dir = Path(selected_dir)
			return jsonify({"path": selected_dir})
	except Exception as e:
		return jsonify({"error": str(e)}), 500
	return jsonify({"path": None})


@app.post("/api/clone")
def api_clone():
	data = request.get_json(force=True, silent=True) or {}
	url = (data.get("url") or "").strip()
	output_dir_input = (data.get("outputDir") or "").strip()
	max_pages = int(data.get("maxPages") or 200)
	if not url:
		return jsonify({"error": "URL is required"}), 400

	# Normalize and validate output dir
	output_dir = None
	if output_dir_input:
		output_dir = Path(output_dir_input).expanduser().resolve()
	else:
		# Default to ./downloads/<host>
		host = urlparse(url).netloc or "site"
		output_dir = Path("downloads") / host
	output_dir.mkdir(parents=True, exist_ok=True)

	try:
		clone_result = clone_site(start_url=url, output_dir=output_dir, max_pages=max_pages)
		global last_selected_output_dir
		last_selected_output_dir = output_dir
		return jsonify({
			"ok": True,
			"savedTo": str(output_dir),
			"pagesCloned": clone_result["pages"] ,
			"assetsDownloaded": clone_result["assets"]
		})
	except Exception as e:
		return jsonify({"error": str(e)}), 500


@app.get("/serve/")
def serve_index_redirect():
	# Redirect root of serving to index.html if present
	if not last_selected_output_dir:
		abort(404)
	index_file = last_selected_output_dir / "index.html"
	if index_file.exists():
		return send_from_directory(last_selected_output_dir, "index.html")
	# Otherwise list directory
	files = sorted(p.name for p in last_selected_output_dir.iterdir())
	return "<br>".join(f'<a href="/serve/{name}">{name}</a>' for name in files)


@app.get("/serve/<path:filename>")
def serve_cloned_file(filename: str):
	if not last_selected_output_dir:
		abort(404)
	directory = last_selected_output_dir
	# Security: resolve within directory
	requested = (directory / filename).resolve()
	if directory not in requested.parents and requested != directory:
		abort(403)
	return send_from_directory(directory, filename)


def run():
	app.run(host="127.0.0.1", port=5000, debug=True)


if __name__ == "__main__":
	run() 