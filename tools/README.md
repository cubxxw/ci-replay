# Refresh the public demo

GitHub Pages publishes `main/docs`. Only put the bundled synthetic example and its screenshots there. Keep repository snapshots and real reports outside the checkout.

Run from the repository root. The Python builder runs the same offline CLI as the README, checks the fixture identity and adds localized link previews and a guide link. When renaming a getting-started heading, update the anchors in both the README and the demo. The offline suite checks both published pages against fresh output.

```sh
python3 -B tools/build_demo.py
python3 -B -m unittest discover -s tests
```

To refresh the pictures, use Node with Playwright and Chromium available locally. Set `CHROME_PATH` if using a local Chrome executable. These are optional maintainer dependencies. The script opens the two generated pages and temporary synthetic reports in an offline context, checks the example on desktop and phone widths and saves previews.

```sh
preview=$(mktemp -d)
node tools/capture_readme.cjs "$preview"
```

Inspect both languages at README width before copying the ten PNGs from the preview directory into `docs/`. Check both live links after the Pages build finishes.

The `pair-*.png` examples come from a temporary copy of the bundled fixture with only Windows removed from push run #4. The capture script runs the offline CLI, opens the comparison and checks that the PR-only failure remains visible with zero mismatches. The published interactive demo keeps both jobs for its original comparison.

The `gate-*.png` examples use a separate copy. In PR run #1 Windows passes, its failed step is removed, and the excluded summary records a failed step called `Verify package contents`. This checks the review prompt without inferring a job’s role from its name.

The `waiting-*.png` examples retain only PR runs #1 and #2 and push run #4. They show a queued second attempt, an in-progress run and a waiting run. Each has a null conclusion and no job details. The capture checks all three statuses via **Inspect sample**.
