"""Build only the bundled example for GitHub Pages. No credentials or live data."""

from html import escape
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "skills/ci-replay/scripts/replay.py"
REPO = "https://github.com/cubxxw/ci-replay"
PAGES = {"index.html": "en", "zh.html": "zh-CN"}
BASE = "https://cubxxw.github.io/ci-replay/"
COPY = {
    "en": (
        "Which failures would you miss without Windows? · CI Replay",
        "Try a GitHub Actions replay. Toggle Windows and Linux to see which of three "
        "sample PR failures disappears, then open the exact step that failed.",
        "Only Linux is selected. One of three sample failures is hidden.",
    ),
    "zh-CN": (
        "少跑 Windows 测试会漏掉什么？ · CI Replay",
        "用三次模拟的 GitHub Actions 失败记录试一试。勾选或取消 Windows 和 Linux，看看哪次 PR 会漏报，再展开查看失败步骤。",
        "只保留 Linux，三次模拟失败中有一次会漏报。",
    ),
}


def share_preview(language):
    title, description, alt = map(escape, COPY[language])
    image = "replay-zh.png" if language == "zh-CN" else "replay-en.png"
    url = BASE + ("zh.html" if language == "zh-CN" else "")
    return f"""<title>{title}</title>
    <meta name="description" content="{description}" />
    <meta property="og:type" content="website" />
    <meta property="og:title" content="{title}" />
    <meta property="og:description" content="{description}" />
    <meta property="og:url" content="{url}" />
    <meta property="og:image" content="{BASE}{image}" />
    <meta property="og:image:alt" content="{alt}" />
    <meta name="twitter:card" content="summary_large_image" />
    <style>
      html[lang="en"] .demo-zh, html[lang="zh-CN"] .demo-en {{ display: none; }}
    </style>"""


# The report updates <html lang> on toggle. Follow it without changing the
# embedded script, its CSP hash or the reader's selected checks.
START_LINKS = f"""
        <a class="demo-en" href="{REPO}#try-it-on-your-project"
           rel="noreferrer" target="_blank" aria-label="Get started on GitHub">Get started ↗</a>
        <a class="demo-zh" href="{REPO}/blob/main/README.zh-CN.md#在自己的项目里试试"
           rel="noreferrer" target="_blank" aria-label="使用指南，前往 GitHub">使用指南 ↗</a>
"""


def render(language):
    """Use the actual report, with localized links for new visitors."""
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
    title = '<title>CI Replay</title>'
    anchor = '<button id="lang">'
    if html.count(title) != 1 or html.count(anchor) != 1:
        raise ValueError("Report header changed. Check the preview and links to GitHub.")
    html = html.replace(title, share_preview(language), 1)
    return html.replace(anchor, START_LINKS + "        " + anchor, 1)


if __name__ == "__main__":
    for name, language in PAGES.items():
        (ROOT / "docs" / name).write_text(render(language), encoding="utf-8")
