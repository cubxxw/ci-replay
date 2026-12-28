"""Keep the public, clickable examples in sync with the offline CLI."""

import unittest

from tools.build_demo import PAGES, ROOT, render


class DemoTest(unittest.TestCase):
    def test_published_examples_are_the_bundled_demo(self):
        for name, lang in PAGES.items():
            with self.subTest(name=name):
                self.assertEqual((ROOT / "docs" / name).read_text(encoding="utf-8"), render(lang))
