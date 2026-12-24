# Compatibility and release checks

## Compatibility matrix

| Target | Coverage | Limits |
| --- | --- | --- |
| Waterfox on Windows, Gecko 153.9.0, build 20261205165715 | Local full and smoke runs, horizontal and vertical tabs, tree moves, groups, loading and unloading the three scripts | Headless disposable profiles. The main suite simulates script loading. The separate Sine 2.3.4.1c panel test uses local Git archives. |
| Waterfox 6.7.9 and 6.7.10 on Ubuntu 24.04 x86-64 | CI target pinned by archive SHA-256 in `.github/workflows/waterfox-smoke.yml` | Check the workflow result for the revision you intend to install. |
| Firefox and Firefox ESR from locked nixpkgs | Linux CI tests the source theme directly and the NixOS wrapper separately | No Waterfox tree or status features. Check the version printed by the job. |
| Latest Firefox and Waterfox releases | Weekly and release-tag CI downloads whatever each vendor currently ships, in `.github/workflows/current-browsers.yml` | Reports new breakage. A failure can come from the browser rather than from the tested commit. |
| Bash on Linux and macOS | Profile installer CI, including upgrades and rollback | Local Windows checks use Git Bash. |
| Windows PowerShell and PowerShell 7 | Local Sine installer regression tests in temporary profiles | Verify the Sine panel separately. |
| Home Manager and NixOS | Linux CI builds against the flake lock and pinned Home Manager input | CI starts the NixOS module’s wrapped Firefox on Linux, verifies the two digests and checks the second launch. |

Read the [API fallback table](readme.md#browser-integration-contracts) after each
browser upgrade. Record browser build, OS, installation method, theme revision
and failing scenario in reports. Share only the relevant Textfox diagnostic.

## Contributor checks

From a Git checkout with Python 3.10+, Node.js, Bash and PowerShell installed,
run the following commands. On Windows use Git Bash for the shell commands
and substitute `python` for `python3` as needed.

```sh
python3 -B tests/check.py
bash tests/profile-installer.sh
bash tests/nix-bundle.sh
python3 -B tests/waterfox-chrome.py --smoke /path/to/waterfox
python3 -B tests/waterfox-chrome.py /path/to/waterfox
python3 -B tests/browser-accessibility.py /path/to/browser
python3 -B tests/nix-profile-gecko.py /path/to/browser
```

The first command parses tracked Python, JavaScript, JSON, Bash and
PowerShell files without running the installers, then runs every tracked
Node test and the Python report and publication tests. Stage new files before checking them. Nix parsing, formatting and
build checks run in the Nix workflow. On Windows also run
`./tests/sine-installer.ps1` in both Windows PowerShell and PowerShell 7.

Both pinned browser workflows run Mondays at 05:17 UTC and support manual dispatch.
`current-browsers.yml` runs at 05:47 UTC against the latest Firefox and
Waterfox. When only that workflow fails, look for renamed browser internals
and keep the old names as fallbacks while a pinned browser still uses them.
The Waterfox matrix verifies both pinned archives and tests them independently.
Only 6.7.9 produces the historical benchmark series. Test source CSS and
AutoConfig against Firefox and Firefox ESR using the same flake lock.
Keep the Sine scripts independently loadable. Declare tree capabilities
by operation in `tab-move-menu.uc.js` and drop requirements in
`tab-drop-position.uc.js`. Test missing methods and geometry in
`tests/tab-logic.test.mjs` before checking real drags. The shared
`tests/waterfox/__init__.py` fixture constructs events from client coordinates
and reads the actual scripts, while each scenario owns its target positions.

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

Run these commands sequentially on an idle machine from a clean checkout
with Python 3.10+ and assertions enabled. Choose a new reports directory
for each revision. Omit `--json` for console output alone.

```sh
python3 tests/waterfox-benchmark.py /path/to/waterfox --json reports/performance.json
python3 tests/waterfox-memory.py /path/to/waterfox --json reports/memory.json
python3 tests/waterfox-memory.py /path/to/waterfox --extended --json reports/extended.json
python3 tests/benchmark-summary.py reports
```

The summary validates all three files before printing. Both schemas require
finite nonnegative times, p95 at least the median, all 18 scenarios and
consistent run metadata. Memory samples must cover every tenth cycle from
zero to the declared count. The reader checks the signed changes and
slopes against the samples. A diagnostic identifies invalid fields.
Only successful benchmark runs enter the CI history.

Schema 2 records the measurement protocol (`waterfox-v1`), origin, GitHub
run and attempt (both null locally). Use a Git checkout for reportable
measurements. The reader checks the full commit ID, calendar build ID,
UTC offset and warm-ups (five memory cycles, three tree pairs and five
stable paints). It also reads schema 1 archives without inferring a missing
attempt or tree warm-up. Keep each revision and schema in its own series.

Every measurement timestamp must be at or after the UTC browser build time.
Check the host clock if a report predates its build. For each tree scenario,
the median and p95 of the total must each cover the corresponding quantile
of toggle, flush and recorded guide updates within 0.0001 ms (one reporting
unit). These quantiles are not additive. Stable paints run outside the pair.

CI supplies independent expectations via `--expect-revision`, `--expect-run`,
`--expect-attempt` (schema 2), `--expect-schema` and `--expect-build`.
Update the baseline build ID with its archive checksum. Offline consistency
checks alone cannot authenticate the source of a report.

| Report format | Workload | Accepted evidence |
| --- | --- | --- |
| 1, early | Historical v1 | No origin, attempt or methodology. Tree warm-up may be absent. |
| 1, with warm-up | Historical v1 | Explicit tree warm-up requires setup time for every row. |
| 2 | waterfox-v1 | Explicit tree warm-up, setup times and provenance in the corresponding files. |

The three files in a round must agree on format and identity. Summarize
different formats and different warm-up coverage separately, even when
they share a workload. Unknown formats and workloads fail before output.
Keep old protocols in `tests/benchmark_contract.py` when changing the
producer. Add a version to the compatibility table and exercise it with
positive and negative reader fixtures before switching the CI expectations.

### Repeated comparisons

Run the three measurement commands above sequentially into fresh directories
per round. For an A/B comparison alternate clean checkouts on the same host
and browser build (A1, B1, B2, A2, A3, B3, B4, A4). Keep the cycle counts, warm-ups
and power settings fixed. For prolonged retention use `--extended --cycles 2000`
in each round. Record interruptions and repeat failed measurements. Never
reuse a previous JSON to fill an incomplete round.

```sh
python3 tests/benchmark-summary.py B1 B2 B3 B4 --expect-revision "$candidate_sha" \
  --base-revision "$baseline_sha" --paired-base A1 A2 A3 A4 > comparison.md
```

Set both SHA variables to full commit IDs. The paired reader requires an even
number of pairs (at least four), schema 2, 50 standard and 2,000 extended
cycles. It checks UTC order across all reports and a common build, methodology,
run and attempt. Each delta is candidate minus baseline within the same pair.
Compare late slopes in both orders. If a repeated excess persists, inspect
child counts, heap, live objects and individual samples and repeat under
controlled load before attributing it to a change. No universal threshold
is inferred from these observations.

The series reader requires at least three distinct rounds per revision.
Compare median, median absolute deviation (MAD) and range across round
medians. The tail columns report the median and worst of the per-round p95
values. A pooled percentile would require the raw timings. Compare native,
CSS and scripted results within each round before attributing differences.
Setup seconds and warm-ups are separate from the measured pairs.

For memory, compare changes and regression slopes over the full series
and the samples at or beyond the midpoint. Both slopes use MiB per 100
cycles. Inspect raw samples and child counts for jumps. The retained
reference checks cover only the instrumented objects. Record host and
workload details separately because matching JSON metadata alone cannot
establish identical machines or background load.

Six fresh offline profiles cover shallow and deep trees under native Waterfox,
the source CSS alone and the same CSS with all three scripts. Each uses the
same vertical tree preferences and batches of 25 lazy tabs. The 100, 300 and
500 tab counts exclude the original blank tab. Depth is 1 or 11. Each size
times 20 collapse/expand pairs after three warm-ups. The first root has four
children or eleven chained descendants. The JSON separates calls to the native
toggle, synchronous guide updates and the remaining style/layout flush forced
by a geometry read. Native calls can trigger layout internally. The total
includes validation and timer overhead. Medians of the parts need not sum
to the total. These measurements exclude rasterization and frame presentation.

The scripted profiles additionally time 40 stable guide paints after five
warm-ups and require zero tracked decoration mutations. A separate profile
times 40 dragover events with eleven descendants and checks the resulting
hierarchy. Drop and favicon scenarios include polling and automation overhead.

Memory runs start with five warm-ups. Standard mode uses one window and 20
fixture tabs for 50 reloads. Extended mode uses two windows of 100 fixture
tabs each for 200 simultaneous reload rounds. Each window also opens, pins,
unpins and closes a tab per round. Use `--cycles 2000` or another positive
multiple of ten for longer runs. Every ten rounds the test minimizes memory,
forces GC/CC, and records parent resident and allocated heap bytes, aggregate
child memory from Gecko, child count, elapsed time and surviving weak references
to menu nodes, indicators and unload callbacks. Remaining tracked objects
at the last checkpoint fail the test. The linear slope includes the baseline
and is expressed in MiB per 100 rounds. Inspect the series alongside the
slope. Process counts, caching and allocation changes can move the readings
independently of retained objects. This exercises script reloads, not physical
memory consumption over a full browsing day.

The Waterfox workflow runs the comparison on manual dispatch, the validation
branch and Mondays. Manual runs use three rounds of 200 extended cycles,
Mondays use three of 2,000 and validation pushes use four pairs of 2,000.
Successful runs publish numbered `run-*` directories, a combined Markdown
summary and an artifact named `waterfox-benchmarks-<run>-<attempt>`
with up to 90 days of retention. Match revision, OS, architecture, browser
version/build and workload before comparing. The revision identifies HEAD,
so local uncommitted changes are not represented by that identifier.
On pushes to the validation branch the same runner resolves `main` once,
measures that commit first in odd pairs and last in even pairs and stores its JSON files under
`previous/`. This keeps the reference fixed across a multi-commit change.

Run `python3 tests/waterfox-layout.py /path/to/waterfox --json layout.json`
for a separate diagnostic. It compares partial and full decoration output
on nested toggles and rotates the order of three rounds with 500 tabs.
Temporary overrides isolate guide pseudo-elements, motion and positioning.
The style probe requests computed color before the geometry read. Both
can trigger synchronous work. Do not interpret either as GPU paint time.
The regular benchmark retains its original measurement sequence.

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
versus selection, reduced motion, compact windows and light and dark themes. Run
`python3 tests/browser-accessibility.py /path/to/browser` with either browser.
At 100% and 200%, check the selected label and address field against sampled
painted backgrounds (4.5 to 1), plus the menu button and keyboard focus ring
(3 to 1). A dark system accent is forced so the ring cannot depend on it. The
same command checks the expanded pinned tab grid. The Waterfox vertical suite also samples the visible status bar.
Run `python3 tests/gecko-accessibility.py /path/to/waterfox` to check
both tab orientations at 100% and 200% in emulated forced colors. Each case
verifies the effective scale and orientation, accessible names and roles,
selection, keyboard outline, address and menu focus, and drag marker geometry.
Vertical tabs also check the disclosure label, expanded state and child
visibility through a collapse and expansion, including the states exposed
by the accessibility service. Focus must return from the menu to the same
named tab. Drag runs in a fresh profile.
The keyboard checks use Gecko focus commands and synthetic arrow keys.
They do not start a screen reader or change desktop settings.
Before a release, also navigate by keyboard through the address bar, sidebar,
tab menus and tree controls in both orientations. Check visible focus, text
clipping at 200% scaling, native high contrast and screen reader labels.
With Narrator or NVDA, verify spoken tab name, selection, address input,
menu button and tree disclosure state. Enable a Windows contrast theme and
repeat focus, selection and drag checks. Restore personal settings afterwards.
Record OS, reader and browser versions, failures and untested steps in the release notes.
The automated checks sample specific states and cannot certify the whole UI.

### Native accessibility evidence

Pushes to main, the validation branch and version tags run a disposable
GitHub-hosted Windows desktop. An explicit dispatch can repeat the probe.
Pull requests skip the native desktop. The job verifies a fresh release,
extracts its ZIP and runs the tests against those packaged assets
on the isolated desktop with
the OS high-contrast flag enabled. The pinned portable NVDA process records
Waterfox speech sequences before synthesis using a test-only scratchpad
plug-in and the silent driver. Inspect all four JSON files in the
`native-accessibility` artifact for the tab, address field, menu, focus
return and vertical disclosure announcements. The disclosure is focused
programmatically. The drag uses synthetic events. These probes do not
verify pronunciation, manual keyboard reachability or subjective legibility.
Never enable this desktop fixture in a personal session.

At 200% the control test targets 512 CSS pixels. A restored window may
enforce a wider minimum, especially with vertical tabs. The test records
the actual width and rejects a viewport wider than 680 CSS pixels.
The address field's available width and estimated placeholder width help
locate possible clipping. Check the images and accessible name manually.
The separate drag profile uses a maximized window.

The successful job produces `textfox-accessibility-<commit>.zip` with the
four JSON records, fourteen PNGs, a report and a manifest. The manifest
binds these files to the commit, version, release ZIP digest, Actions run
and attempt. Failed jobs keep separate diagnostics. Download the artifact
and extract the outer Actions wrapper. Keep the inner ZIP intact. With
the three release files in ../candidate, verify from the reviewed checkout
using the expected run number and attempt from the Actions page.

```sh
commit=$(git rev-parse HEAD)
python3 tools/release.py ../candidate --verify
python3 -B tests/accessibility_evidence.py ../candidate \
  "../textfox-accessibility-$commit.zip" --revision "$commit" \
  --run "$GITHUB_RUN_ID" --attempt "$GITHUB_RUN_ATTEMPT"
```

Compare the printed SHA-256 with the trusted job summary. The checksum
inside the archive alone cannot authenticate its origin. Actions retention
is temporary. Preserve the verified ZIP beside the reviewed release assets.
To attach it after publication, run Test Sine Installer manually on the
version tag with `attach_evidence` enabled. This repeats the matrix. Only
the attachment job can write to releases. It verifies the existing release
manifest and ZIP against the new evidence and refuses to replace an asset.
Record the exact evidence SHA-256, run URL and the human review below in
the release notes. A changed commit needs a new matching evidence package.

For each authorized native session record OS build, reader and version,
browser build and contrast theme. Use one row per combination below.
Transcribe actual announcements and note focus loss or clipped controls.
Leave untested cells marked as such. Emulation cannot fill these cells.

| Tabs | Scale | Spoken tab and selection | Address and menu focus | Tree state | Contrast and drag |
| --- | --- | --- | --- | --- | --- |
| Horizontal | 100% | Untested | Untested | N/A | Untested |
| Horizontal | 200% | Untested | Untested | N/A | Untested |
| Vertical | 100% | Untested | Untested | Untested | Untested |
| Vertical | 200% | Untested | Untested | Untested | Untested |

## Package inventory

The local Sine installer validates the staged preferences before restoring
personal CSS. Text headings need labels. Checkboxes default to false.
Dropdowns need labeled, unique values including their default. Each control
must have a unique property. The checkbox keys and non-default dropdown
choices must match the distributed `textfox.sine.*` CSS queries.

The Bash and local Sine installers validate the source inventory before
copying only its listed assets and the inventory itself into the staged
chrome directory. Unlisted files and folders in the source are skipped,
including on updates. Both installers recheck the staged distribution
before restoring personal overrides. A missing or zero-byte file listed in
`chrome/required-files.txt` stops installation before the active package
is moved. If that happens, obtain a complete checkout or extract the
verified ZIP again. Each installer carries a generated SHA-256 digest of the
full inventory (one LF per line). This detects a missing entry even if the
count was adjusted. The digest covers names, not file contents. Verify the ZIP
checksum before extraction. Do not regenerate an inventory to repair a download.

After staging asset additions, moves or removals, run
`python3 tools/release.py --inventory` and stage `chrome/required-files.txt`
and the generated digest and path rule changes in `tools/profile-installer.sh` and
`tools/install-sine.ps1`. Review the staged diff before committing.
The generator takes the path list from the Git index and reads the working
files. It rejects case collisions even on Linux. The first line counts the remaining
paths relative to `chrome/`, in strict ASCII order, excluding the list itself.
Both installers reject duplicate and unordered paths. Keep script names
in sync with `theme.json`, which also supplies the browser test load order.
`python3 -B tests/check.py` checks the tracked working files and the release
builder applies the same checks to committed ZIP bytes. Both check local CSS
imports and URLs relative to each stylesheet, including files outside the
default import chain. Use the existing double-quoted URL syntax in entry
points and icons so the Nix bundler can inline and rewrite them.

The checkout and ZIP checks validate the Sine ID, name, version, entry
points and scripts. They check control types, labels, defaults and choices
against the packaged CSS. The bundled user.js format is restricted to one
boolean user_pref declaration per line plus whitespace and line comments.
The last declaration of each required preference must enable it.

Exercise the actual consumers in disposable profiles from a trusted checkout.
These commands build and verify HEAD before extracting and running its scripts.
Pass a release directory as a second argument to test an existing build for
the same commit. Use Bash on Linux or macOS and PowerShell 7 on Windows.

```sh
python3 -B tests/release-consumption.py bash
python -B tests/release-consumption.py sine
```

The builder and installers share negative cases for empty controls, a blank
theme ID and a comment-only user.js. Only the relevant installer runs for
each malformed input. Each must leave the active profile files untouched.

Bash uses `sha256sum` or `shasum -a 256`. If a new profile requests
`user.js`, the installer checks the staged file with `awk` before swapping
the theme. Keep each required preference on a separate line in the shipped
double-quoted format. Use blank lines or whole-line `//` comments.
Block comments are unsupported and rejected, even around just one preference.
A missing, empty or incomplete file stops the install.
Declining the file or having one already skips this check.

| Channel | Update contract |
| --- | --- |
| Bash | Validate the staged theme before swapping it. Preserve personal configuration and managed entry points. |
| Local Sine | Check the same files and script registrations. Preserve personal configuration and the existing enabled state. |
| Home Manager | Generate both configuration files and compose profile entry points. Build checks require every listed path in each profile. |
| Nix wrapper | Inline styles and copy icons. Bundle tests compare every listed icon. AutoConfig preserves edited destinations. |

### Installer states and recovery

Close the browser before retrying. Keep the entire backup directory until
the profile works. Use the same profile and local mod ID on a retry.

| State | Bash profile | Local Sine |
| --- | --- | --- |
| Absent or managed | Install into a free destination or update a marked package. Removal of an absent package does nothing. | Validate the local registry entry and package identity. Preserve a disabled entry on update. |
| Occupied or locked | Stop on a foreign package, an unowned first-install entry point or a live lock. | Stop on a conflicting registration, unverified folder or busy lock. |
| Preparing | Build and check the package in `pending` under the marked backup. | Validate `staged` and write `mods.new.json` before recording the journal. |
| Publishing | Archive replaced files in `previous`. Publish without replacing a destination that appeared concurrently. | Move the old package to `previous`, publish the new one unless removing, then compare the registry bytes and replace atomically. |
| Handled failure | Undo published and saved moves in reverse order. | Undo package moves and restore a missing registry from the backup. Preserve a concurrent registry edit. |
| Interrupted | On retry, restore only missing destinations from a marked backup. Keep already published files. | A pending replacement permits recovery after ownership checks. A first-install receipt links an unregistered package to its staging run. A consumed replacement plus registry and backup indicates commit. |
| Complete | Retire `.in-progress`. Keep replaced files for manual recovery. | Move the journal to `finished`. Keep the registry backup and any previous package. |

If ownership, the journal or a backup cannot be verified, stop and inspect
the active files and the indicated run together. Never replay an old registry
over a newer one. Preserve evidence of incomplete rollback for the next retry.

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
4. Build from a clean checkout of the reviewed commit. Use a new output
   directory that does not exist yet. The builder stages all three files in
   temporary storage under the destination parent, compares them with the
   expected bytes and renames the complete directory into place. If interrupted
   before publication, a hard kill may leave a temporary .textfox-release-*
   directory. Never distribute that directory. Retry with the original target
   if absent, or verify an existing candidate with --verify.
   The builder reads HEAD, ignoring uncommitted files. It packages
   the theme, installers, Nix sources, license, guides and screenshots with LF as stored
   in Git, fixed ZIP timestamps and permissions from the Git tree. It omits
   development tools, tests and CI. Use the Git checkout for development.
   Compare the manifest and digest with the Waterfox baseline CI candidate.
   Verification rebuilds and compares all three files byte for byte.

```sh
python3 tools/release.py ../candidate
python3 tools/release.py ../candidate --verify
(cd ../candidate && sha256sum -c SHA256SUMS)
```

5. After review, attach textfox.zip, SHA256SUMS, release.json and the
   [native evidence ZIP](#native-accessibility-evidence) for this commit. Record
   the tested revisions, CI links and accessibility limitations. GitHub's
   automatic source archives have different contents. Do not substitute them
   when checking the published digest.

The Sine repository installer follows main. For reproducibility use a verified
tagged checkout with the [local installer](readme.md#instalação-local-e-configuração).

## Update and rollback

1. Record the active profile, browser build, revision, installation channel
   and Nix generation where applicable. Close the browser. Keep a private
   backup of the profile, overrides and lock file outside the installation.
2. Test the candidate on a disposable profile first. Use the same channel to
   update and revert. Keep old packages until the second launch succeeds.
   - Bash users run `bash tf-install.sh` from the verified checkout. For
     rollback run it from the previous checkout. Preserve edited config files
     and review conflicts in `chrome/textfox-backups/`.
   - For Sine, pause automatic updates during recovery. Reinstall from the
     verified local checkout with `tools/install-sine.ps1`. Preserve pending
     receipts and `chrome/textfox-sine-backups/`. Follow the installer recovery
     instructions in the README before switching revisions.
   - For manual installs restore the matching CSS, icons and scripts together.
     Merge compatible overrides from the backup.
   - For Home Manager or NixOS restore the previous configuration and lock,
     then activate it or switch to the recorded generation. If the wrapper
     reports local edits, save and reconcile them before retrying.
3. Restart twice. Verify the address bar, focus, tab order, overrides and
   enabled scripts. If recovery fails, close the browser and restore the
   saved profile to a separate directory for inspection. Keep both copies.
