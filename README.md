# MarkRead

A lightweight, native, offline Markdown reader for Linux. No browser engine or editor.

## Install (Ubuntu 22.04+ / Debian)

Download `markread_0.1.0_all.deb` from [Releases](https://github.com/zohidillo/markread/releases) or the successful [Actions build](https://github.com/zohidillo/markread/actions), then run `sudo apt install ./markread_0.1.0_all.deb`. Right-click a Markdown file, select Open With → MarkRead, and set it as default if desired. Or run `xdg-mime default markread.desktop text/markdown`.

## Features

- Read-only Markdown, headings, formatting, tables, task lists and code blocks.
- File/folder navigation (one directory), clickable contents, local Markdown links.
- Search, zoom, light/dark/sepia, fullscreen focus, code copy.
- Local bookmark, reading position, automatic reload, PNG/GIF local images.
- No telemetry, scripts, automatic external requests or shell execution. Raw HTML is displayed as text. External links are shown rather than launched.

## Development

Python 3.10+, Tk 8.6 and Mistune 3.2.1. Install `python3-tk` using apt and `pip install -r requirements.txt` in a virtual environment. Run `python3 markread.py README.md`. Test with `xvfb-run -a python3 tests/smoke.py`. Package with `bash packaging/build-deb.sh`.

First preview (0.1.0): no syntax highlighting, PDF export, recursive folder tree, JPEG support or AppImage yet. Native GUI is not an exact browser-style GFM renderer. No startup/RAM benchmark yet.
