# Compatibility and release checks

## Compatibility matrix

| Target | Coverage | Limits |
| --- | --- | --- |
| Waterfox on Windows, Gecko 153.9.0, build 20261205165715 | Local full and smoke runs, horizontal and vertical tabs, tree moves, groups, loading and unloading the three scripts | Headless disposable profiles. The main suite simulates script loading. The separate Sine 2.3.4.1c panel test uses local Git archives. |
| Waterfox 6.7.9 on Ubuntu 24.04 x86-64 | CI target pinned by archive SHA-256 in [waterfox-smoke.yml](.github/workflows/waterfox-smoke.yml) | Check the workflow result for the revision you intend to install. |
| Latest Firefox | CSS installation and generated Nix styles | Waterfox tree and status features require Waterfox. Verify Firefox on its own before claiming version support. |
| Bash on Linux and macOS | Profile installer CI, including upgrades and rollback | Local Windows checks use Git Bash. |
| Windows PowerShell and PowerShell 7 | Local Sine installer regression tests in temporary profiles | Verify the Sine panel separately. |
| Home Manager and NixOS | Linux CI builds against the flake lock and pinned Home Manager input | CI starts the NixOS module’s wrapped Firefox on Linux, verifies the two digests and checks the second launch. |

Read the [API fallback table](readme.md#browser-integration-contracts) after each
browser upgrade. Record browser build, OS, installation method, theme revision
and failing scenario in reports. Share only the relevant Textfox diagnostic.

## Distribution recovery and integration checks

Run `python3 tests/sine-panel.py /path/to/waterfox /path/to/trusted/chrome`
with the Sine loader installed in Waterfox. The second argument supplies only
the JS and utils directories. Use a checkout containing the historical commit
`aa2115c` and the candidate HEAD. The test opens real Sine settings in a new
offline profile, feeds local archives and simulated GitHub timestamps to the
download layer, and checks installation, upgrade, file contents and script activation.
It does not exercise GitHub transport or update the user's profile.

The Nix job builds Home Manager profiles and the NixOS wrapper. Run
`python3 tests/nix-wrapper.py /path/to/wrapped/firefox` to verify actual
startup, CSS integrity and a repeat launch in a fresh offline profile.
The AutoConfig tests also simulate interruption between safe-stream renames.

## Performance

Run `python3 tests/waterfox-benchmark.py /path/to/waterfox` on an idle machine.
The weekly and manually dispatched Waterfox jobs also run this command.
Run Python with assertions enabled. Preparation uses batches of 25 tabs with a
30-second command timeout and a session budget of 240 seconds checked between
batches. The log reports setup time for each increment separately.
Each group has a root and four children. The script opens lazy blank tabs,
warms up five times and measures 40 synchronous calls per size. It checks that
all rows have guides and repeated paints produce zero tracked DOM mutations.
Measurements exclude browser startup, layout, rasterization and tab creation.

Local Windows baseline and two runs after skipping unchanged row decorations,
in milliseconds. The two runs show the variability of wall-clock timings.

| Tabs | Baseline median / p95 | First median / p95 | Second median / p95 | Mutations per paint before → after |
| ---: | ---: | ---: | ---: | ---: |
| 100 | 1.74 / 2.40 | 1.16 / 2.61 | 0.92 / 2.31 | 100 → 0 |
| 300 | 5.66 / 8.86 | 3.60 / 5.78 | 2.64 / 4.11 | 300 → 0 |
| 500 | 9.92 / 14.29 | 9.65 / 17.94 | 5.06 / 7.66 | 500 → 0 |

Compare multiple runs on the same hardware. Investigate sustained changes in
the median and tail separately. Keep timing out of pass/fail criteria.

## Accessibility

Every Monday at 05:17 UTC the full Waterfox workflow checks keyboard focus
versus selection, reduced motion, compact windows and the toolbar foreground
against the theme background in light and dark fixtures (minimum 4.5 to 1).
Before a release, also navigate by keyboard through the address bar, sidebar,
tab menus and tree controls in both orientations. Check visible focus, text
clipping at 200% scaling, native high contrast and screen reader labels.
Record the environment, failures and exceptions in the release notes.
The automated checks sample specific states and cannot certify the whole UI.

## Release procedure

1. Review changes to privileged scripts and the [compatibility matrix](#compatibility-matrix).
   Review pinned actions, the browser checksum, the Nix lock and the inspector
   driver each month and after upstream fixes. Update pins in reviewed changes.
   Keep the inspector's Python dependencies isolated in its own virtualenv.
2. Set a new version in `theme.json`. Update installation examples and document
   configuration migrations. Run the [browser checks](readme.md#running-the-checks),
   installer suites, benchmark and manual accessibility checks on a clean checkout.
3. After review, create an annotated tag named `v<theme.json version>` on the
   tested commit. Push the tag only when authorized. Never move a published tag.
   All four workflows run on version tags. The Waterfox job verifies the version
   and logs the commit and ZIP digest. Wait for all jobs to pass.
4. Rebuild the archive on the same Linux runner toolchain from the tagged commit
   using the commands below. Compare its digest with the tag job before attaching
   it to the release. Include the full commit, SHA-256, CI links, tested versions
   and known limitations. GitHub's automatic archives can have different bytes.

```sh
git rev-parse HEAD
git archive --format=zip --prefix=textfox/ HEAD > textfox.zip
sha256sum textfox.zip
```

The Sine repository installer follows main. For reproducibility use a verified
tagged checkout with the [local installer](readme.md#instalação-local-e-configuração).
To roll back, back up local edits, reinstall the previous verified revision and
restore compatible overrides.
