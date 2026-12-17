import json
import shutil
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"


def main():
    if DIST.exists():
        shutil.rmtree(DIST)

    shutil.copytree(ROOT / "web", DIST)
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


if __name__ == "__main__":
    main()
