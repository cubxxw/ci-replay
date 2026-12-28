"""Build only the bundled example for GitHub Pages. No credentials or live data."""

import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "skills/ci-replay/scripts/replay.py"
REPO = "https://github.com/cubxxw/ci-replay"
PAGES = {"index.html": "en", "zh.html": "zh-CN"}


def render(language):
    """Use the actual report, with a return link to the project's README."""
    with TemporaryDirectory() as directory:
        out = Path(directory) / "example.html"
        result = subprocess.run(
            [
                sys.executable, "-B", str(CLI), "--demo", "--drop", "Windows",
                "--gate", "Merge gate", "--lang", language, "--html", str(out), "--json",
            ],
            check=True, capture_output=True, text=True, encoding="utf-8",
        )
        data = json.loads(result.stdout)
        if data.get("synthetic") is not True or data["repo"] != "example/synthetic":
            raise ValueError("Refusing to publish anything but the bundled example")
        html = out.read_text(encoding="utf-8")
    anchor = '<button id="lang">'
    if html.count(anchor) != 1:
        raise ValueError("Report header changed. Check the link back to GitHub.")
    suffix = "/blob/main/README.zh-CN.md" if language == "zh-CN" else "#readme"
    link = f'<a href="{REPO}{suffix}" rel="noreferrer" target="_blank">GitHub ↗</a>'
    return html.replace(anchor, link + anchor, 1)


if __name__ == "__main__":
    for name, language in PAGES.items():
        (ROOT / "docs" / name).write_text(render(language), encoding="utf-8")
