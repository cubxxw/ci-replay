"""Keep the public, clickable examples in sync with the offline CLI."""

import unittest

from tools.build_demo import PAGES, ROOT, render


class DemoTest(unittest.TestCase):
    def test_published_examples_are_the_bundled_demo(self):
        for name, lang in PAGES.items():
            with self.subTest(name=name):
                self.assertEqual((ROOT / "docs" / name).read_text(encoding="utf-8"), render(lang))

    def test_share_cards_point_to_bundled_screenshots(self):
        for name, image in [('index.html', 'replay-en.png'), ('zh.html', 'replay-zh.png')]:
            with self.subTest(name=name):
                page = (ROOT / 'docs' / name).read_text(encoding='utf-8')
                self.assertIn(f'property="og:image" content="https://cubxxw.github.io/ci-replay/{image}"', page)
                self.assertTrue((ROOT / 'docs' / image).is_file())
                self.assertIn('property="og:description"', page)
                self.assertNotIn('<title>CI Replay</title>', page)

    def test_readmes_show_both_failure_examples(self):
        for guide, lang in (("README.md", "en"), ("README.zh-CN.md", "zh")):
            for example in ("pair", "gate"):
                with self.subTest(guide=guide, example=example):
                    image = f"docs/{example}-{lang}.png"
                    self.assertIn(f"]({image})", (ROOT / guide).read_text(encoding="utf-8"))
                    self.assertTrue((ROOT / image).read_bytes().startswith(b"\x89PNG\r\n\x1a\n"))

    def test_guide_links_reach_the_install_section(self):
        for readme, heading in [
            ("README.md", "Try it on your project"),
            ("README.zh-CN.md", "在自己的项目里试试"),
        ]:
            with self.subTest(readme=readme):
                anchor = "#" + heading.lower().replace(" ", "-")
                text = (ROOT / readme).read_text(encoding="utf-8")
                self.assertIn("## " + heading + "\n", text)
                self.assertIn(f"]({anchor})", text)
                for name in PAGES:
                    page = (ROOT / "docs" / name).read_text(encoding="utf-8")
                    self.assertIn(anchor + '"', page)
