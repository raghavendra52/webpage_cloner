from __future__ import annotations

import os
import re
import time
import hashlib
from collections import deque
from dataclasses import dataclass
from html import unescape
from pathlib import Path
from typing import Iterable, Set, Tuple, Dict
from urllib.parse import urljoin, urlparse, urlunparse

import requests
from bs4 import BeautifulSoup


@dataclass
class CloneStats:
	pages: int = 0
	assets: int = 0


ALLOWED_CONTENT = {
	"text/html",
	"text/css",
	"application/javascript",
	"text/javascript",
	"image/png",
	"image/jpeg",
	"image/gif",
	"image/webp",
	"image/svg+xml",
	"font/woff",
	"font/woff2",
	"application/font-woff",
	"application/octet-stream",
	"application/json",
}


DEFAULT_HEADERS = {
	"User-Agent": "SiteCloner/1.0 (+https://example.local)"
}


CSS_URL_PATTERN = re.compile(r"url\((?!data:)(['\"]?)(.*?)\1\)")


def sanitize_filename(path_part: str) -> str:
	# Remove query and unsafe characters
	hash_suffix = ""
	if "?" in path_part or "#" in path_part:
		hash_suffix = "-" + hashlib.sha1(path_part.encode("utf-8")).hexdigest()[:8]
		path_part = path_part.split("?")[0].split("#")[0]
	path_part = path_part.replace(":", "_")
	path_part = path_part.replace("|", "_")
	path_part = path_part.replace("*", "_")
	path_part = path_part.replace("\"", "_")
	path_part = path_part.replace("<", "_").replace(">", "_")
	path_part = path_part.rstrip("/")
	if not path_part:
		return "index" + hash_suffix + ".html"
	return path_part + hash_suffix


def ensure_parent(path: Path) -> None:
	path.parent.mkdir(parents=True, exist_ok=True)


def is_same_origin(a: str, b: str) -> bool:
	pa, pb = urlparse(a), urlparse(b)
	return (pa.scheme, pa.netloc) == (pb.scheme, pb.netloc)


def request_url(url: str) -> requests.Response:
	resp = requests.get(url, headers=DEFAULT_HEADERS, timeout=20)
	resp.raise_for_status()
	return resp


def save_binary(content: bytes, dest: Path) -> None:
	ensure_parent(dest)
	with open(dest, "wb") as f:
		f.write(content)


def save_text(content: str, dest: Path) -> None:
	ensure_parent(dest)
	with open(dest, "w", encoding="utf-8", newline="") as f:
		f.write(content)


def map_url_to_local(start_url: str, url: str, output_dir: Path) -> Tuple[Path, str]:
	parsed = urlparse(url)
	path = parsed.path
	if not path or path.endswith("/"):
		filename = "index.html"
		local_path = output_dir / (path.lstrip("/") or "") / filename
	else:
		local_path = output_dir / path.lstrip("/")
	# If no extension and looks like HTML route, add .html
	if local_path.suffix == "":
		local_path = local_path.with_suffix(".html")
	return local_path, str(local_path.relative_to(output_dir))


def rewrite_html_urls(html: str, page_url: str, output_dir: Path, start_url: str) -> Tuple[str, Set[str], Set[str]]:
	soup = BeautifulSoup(html, "html.parser")
	asset_links: Set[str] = set()
	page_links: Set[str] = set()

	def absolutize(u: str | None) -> str | None:
		if not u:
			return None
		u = unescape(u.strip())
		if u.startswith("data:"):
			return None
		return urljoin(page_url, u)

	# Attributes to consider
	for tag, attr in [
		("a", "href"),
		("link", "href"),
		("script", "src"),
		("img", "src"),
		("source", "src"),
		("video", "src"),
		("video", "poster"),
		("audio", "src"),
		("iframe", "src"),
	]:
		for el in soup.find_all(tag):
			val = el.get(attr)
			abs_url = absolutize(val)
			if not abs_url:
				continue
			if tag == "a":
				# Consider only same-origin HTML pages
				if is_same_origin(start_url, abs_url):
					page_links.add(abs_url)
					local_path, rel = map_url_to_local(start_url, abs_url, output_dir)
					el[attr] = rel
			else:
				asset_links.add(abs_url)
				local_path, rel = map_url_to_local(start_url, abs_url, output_dir)
				el[attr] = rel

	return str(soup), page_links, asset_links


def rewrite_css_urls(css_text: str, css_url: str, output_dir: Path, start_url: str) -> Tuple[str, Set[str]]:
	assets: Set[str] = set()

	def repl(match: re.Match) -> str:
		q, url_in = match.group(1), match.group(2).strip()
		abs_url = urljoin(css_url, url_in)
		if abs_url.startswith("data:"):
			return match.group(0)
		assets.add(abs_url)
		local_path, rel = map_url_to_local(start_url, abs_url, output_dir)
		return f"url({q}{rel}{q})"

	rewritten = CSS_URL_PATTERN.sub(repl, css_text)
	return rewritten, assets


def clone_site(start_url: str, output_dir: Path, max_pages: int = 200) -> Dict[str, int]:
	parsed_start = urlparse(start_url)
	if not parsed_start.scheme:
		start_url = "https://" + start_url
	parsed_start = urlparse(start_url)
	if not parsed_start.netloc:
		raise ValueError("Invalid URL")

	visited_pages: Set[str] = set()
	queued: deque[str] = deque([start_url])
	stats = CloneStats()

	while queued and len(visited_pages) < max_pages:
		current = queued.popleft()
		if current in visited_pages:
			continue
		try:
			resp = request_url(current)
		except Exception:
			continue

		content_type = resp.headers.get("Content-Type", "").split(";")[0].strip()
		if content_type != "text/html":
			# Save non-html directly
			local_path, _ = map_url_to_local(start_url, current, output_dir)
			save_binary(resp.content, local_path)
			stats.assets += 1
			visited_pages.add(current)
			continue

		html_text = resp.text
		rewritten_html, page_links, asset_links = rewrite_html_urls(html_text, current, output_dir, start_url)

		# Download and rewrite CSS assets separately to fix their url() refs
		fixed_asset_links: Set[str] = set()
		for asset_url in asset_links:
			try:
				asset_resp = request_url(asset_url)
			except Exception:
				continue
			atype = asset_resp.headers.get("Content-Type", "").split(";")[0].strip()
			local_path, rel = map_url_to_local(start_url, asset_url, output_dir)
			if atype == "text/css":
				css_text = asset_resp.text
				css_rewritten, css_assets = rewrite_css_urls(css_text, asset_url, output_dir, start_url)
				save_text(css_rewritten, local_path)
				stats.assets += 1
				for cu in css_assets:
					try:
						cres = request_url(cu)
						cpath, _ = map_url_to_local(start_url, cu, output_dir)
						save_binary(cres.content, cpath)
						stats.assets += 1
					except Exception:
						continue
			else:
				save_binary(asset_resp.content, local_path)
				stats.assets += 1

		# Save rewritten HTML
		local_html_path, _ = map_url_to_local(start_url, current, output_dir)
		save_text(rewritten_html, local_html_path)
		stats.pages += 1
		visited_pages.add(current)

		# Enqueue new pages
		for link in page_links:
			if link not in visited_pages and is_same_origin(start_url, link):
				queued.append(link)

	return {"pages": stats.pages, "assets": stats.assets} 