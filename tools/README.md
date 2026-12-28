# Refresh the public demo

GitHub Pages publishes `main/docs`. Only put the bundled synthetic example and its screenshots there. Keep repository snapshots and real reports outside the checkout.

Run from the repository root. The Python builder runs the same offline CLI as the README, checks the fixture identity and adds a link back to GitHub. The offline suite checks both published pages against fresh output.

```sh
python3 -B tools/build_demo.py
python3 -B -m unittest discover -s tests
```

To refresh the pictures, use Node with Playwright and Chromium available locally. Set `CHROME_PATH` if using a local Chrome executable. These are optional maintainer dependencies. The script opens only the two generated files in an offline context, checks the example on desktop and phone widths and saves previews.

```sh
preview=$(mktemp -d)
node tools/capture_readme.cjs "$preview"
```

Inspect both languages at README width before copying the four PNGs from the preview directory into `docs/`. Check both live links after the Pages build finishes.
