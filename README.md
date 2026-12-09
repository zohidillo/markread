# MarkRead

A lightweight, native, offline Markdown reader for Linux. No browser engine or editor.

## Install (Ubuntu 22.04+ / Debian)

Download `markread_0.2.0_all.deb` from [Releases](https://github.com/zohidillo/markread/releases) or the successful [Actions build](https://github.com/zohidillo/markread/actions), then run `sudo apt install ./markread_0.2.0_all.deb`. Right-click a Markdown file, select Open With → MarkRead, and set it as default if desired. Or run `xdg-mime default markread.desktop text/markdown`.

## Features

- Read-only Markdown, headings, formatting, tables, task lists and code blocks.
- File/folder navigation (one directory), clickable contents, local Markdown links.
- Search, zoom, light/dark/sepia, fullscreen focus, code copy.
- Local bookmark, reading position, automatic reload, PNG/GIF local images.
- Redesigned native reading surface, responsive margins, collapsible find bar, modern themes, syntax-highlighted code blocks and visible reading progress.
- No telemetry, scripts, automatic external requests or shell execution. Raw HTML is displayed as text. External links are shown rather than launched.

## Development

Python 3.10+, Tk 8.6, Mistune 3.2.1 and Pygments. Install `python3-tk` using apt and `pip install -r requirements.txt` in a virtual environment. Run `python3 redesign.py README.md`. Test with `xvfb-run -a python3 tests/smoke.py`. Package with `bash packaging/build-deb.sh`.

Preview (0.2.0): no PDF export, recursive folder tree, JPEG support or AppImage yet. Native GUI is not an exact browser-style GFM renderer. No startup/RAM benchmark yet.
