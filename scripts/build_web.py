import hashlib
import json
import os
import shutil
from pathlib import Path
from urllib.request import urlopen


ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
BACKEND_WHEEL = "tkinter_web_backend-0.1.4-py3-none-any.whl"
BACKEND_URL = (
    "https://files.pythonhosted.org/packages/c0/21/"
    "5317201f87f2dbf8572c85730deb19282b8bfb0b6e3b49cc61d63e1879cd/"
    + BACKEND_WHEEL
)
BACKEND_SHA256 = "8806caecaaeeae02fe6dc56140fe1fcc73a20c4cd502a1589751f6e72cbac5f3"


def main():
    wheel_path = os.environ.get("SPACEWAR_BACKEND_WHEEL")
    if wheel_path:
        wheel = Path(wheel_path).read_bytes()
    else:
        with urlopen(BACKEND_URL, timeout=30) as response:
            wheel = response.read()
    if hashlib.sha256(wheel).hexdigest() != BACKEND_SHA256:
        raise ValueError("Tkinter web backend wheel has an unexpected checksum")

    if DIST.exists():
        shutil.rmtree(DIST)

    shutil.copytree(
        ROOT / "web",
        DIST,
        ignore=shutil.ignore_patterns("client_secret_*.json"),
    )
    (DIST / "vendor" / BACKEND_WHEEL).write_bytes(wheel)
    shutil.copy2(ROOT / "main.py", DIST / "main.py")
    shutil.copytree(
        ROOT / "assets",
        DIST / "assets",
        ignore=shutil.ignore_patterns("*.jpg"),
    )

    assets = sorted(path.name for path in (DIST / "assets").glob("*.gif"))
    (DIST / "assets.json").write_text(
        json.dumps(assets, indent=2) + "\n",
        encoding="utf-8",
    )

    version = build_version()
    rewrite(DIST / "index.html", {
        '<link rel="stylesheet" href="style.css">':
            f'<meta name="build-version" content="{version}">\n'
            f'  <link rel="stylesheet" href="style.css?v={version}">',
        '<script type="module" src="bootstrap.js">':
            f'<script type="module" src="bootstrap.js?v={version}">',
    })
    rewrite(DIST / "bootstrap.js", {
        'from "./auth.js"': f'from "./auth.js?v={version}"',
        'from "./saves.js"': f'from "./saves.js?v={version}"',
    })


def build_version():
    # A content hash changes whenever any published file changes, including uncommitted edits.
    digest = hashlib.sha256()
    for path in sorted(DIST.rglob("*")):
        if path.is_file():
            digest.update(path.relative_to(DIST).as_posix().encode())
            digest.update(path.read_bytes())
    return digest.hexdigest()[:10]


def rewrite(path, replacements):
    text = path.read_bytes().decode("utf-8")
    for old, new in replacements.items():
        if text.count(old) != 1:
            raise ValueError(f"Expected exactly one {old!r} in {path.name}")
        text = text.replace(old, new)
    path.write_bytes(text.encode("utf-8"))


if __name__ == "__main__":
    main()
