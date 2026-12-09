#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
version=0.2.0
out=${1:-dist}
mkdir -p "$out"
stage=$(mktemp -d)
trap 'rm -rf "$stage"' EXIT
install -d "$stage/DEBIAN" "$stage/usr/bin" "$stage/usr/lib/markread" "$stage/usr/share/applications" "$stage/usr/share/icons/hicolor/scalable/apps" "$stage/usr/share/doc/markread"
cat > "$stage/DEBIAN/control" <<EOF
Package: markread
Version: $version
Architecture: all
Maintainer: MarkRead contributors
Depends: python3 (>= 3.10), python3-tk, python3-pygments, fonts-dejavu-core
Section: utils
Priority: optional
Description: Lightweight offline Markdown reader
 Native read-only viewer with contents, search and reading position.
EOF
install -m644 markread.py "$stage/usr/lib/markread/markread.py"
install -m644 redesign.py "$stage/usr/lib/markread/redesign.py"
# Bundle the pinned parser so Ubuntu 22.04 does not need a newer system package.
python3 - "$stage" <<'PY'
import importlib.metadata, mistune, pathlib, shutil, sys
stage=pathlib.Path(sys.argv[1]); dist=importlib.metadata.distribution('mistune')
assert dist.version=='3.2.1', dist.version
shutil.copytree(pathlib.Path(mistune.__file__).parent,stage/'usr/lib/markread/mistune',ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
for f in dist.files:
    if str(f).endswith('/LICENSE'):
        shutil.copyfile(dist.locate_file(f),stage/'usr/share/doc/markread/mistune-LICENSE')
PY
cat > "$stage/usr/bin/markread" <<'EOF'
#!/bin/sh
exec /usr/bin/python3 /usr/lib/markread/redesign.py "$@"
EOF
chmod 755 "$stage/usr/bin/markread"
install -m644 packaging/markread.desktop "$stage/usr/share/applications/markread.desktop"
install -m644 packaging/markread.svg "$stage/usr/share/icons/hicolor/scalable/apps/markread.svg"
if [ -f LICENSE ]; then install -m644 LICENSE "$stage/usr/share/doc/markread/copyright"; fi
dpkg-deb --root-owner-group --build "$stage" "$out/markread_${version}_all.deb"
