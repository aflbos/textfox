# CLAUDE.md

This file provides guidance for working in this repository.

## Technical audits

For every new technical audit, replace `AUDITORIA.md` at the repository root
with the complete latest report in Brazilian Portuguese. Identify the audited
commit, compare prior scores and distinguish fresh tests from reused evidence.
Keep the report portable, without local paths or personal profile data.
Preserve the audit snapshot during implementation work until the next audit.

## What this is

Textfox is a Gecko userChrome CSS theme for TUI enthusiasts. This fork adds Waterfox styling and optional JavaScript for the local Sine mod. It includes Bash and PowerShell installers and a Nix flake.

## Commands

**Nix formatting (CI enforced):**
```sh
nix run --inputs-from . nixpkgs#nixfmt-tree        # format Nix files
nix run --inputs-from . nixpkgs#nixfmt-tree -- --ci  # check in CI
```

**Install/uninstall (manual testing):**
```sh
bash tf-install.sh    # interactive install to a Firefox profile
bash tf-uninstall.sh  # interactive uninstall
```

Run these checks for the paths you change. The browser tests use disposable offline profiles.

```sh
bash tests/profile-installer.sh
bash tests/nix-bundle.sh
python3 -B tests/check.py
python3 tests/waterfox-chrome.py --smoke /path/to/waterfox
python3 tests/nix-profile-gecko.py /path/to/firefox
python3 tests/nix-wrapper.py /path/to/wrapped/firefox
python3 tests/sine-panel.py /path/to/waterfox /path/to/trusted/chrome
python3 tests/browser-accessibility.py /path/to/browser
python3 tests/waterfox-benchmark.py /path/to/waterfox
python3 tests/waterfox-memory.py --extended /path/to/waterfox
nix build --impure --no-link --print-build-logs --file tests/home-manager.nix
nix flake check --no-update-lock-file --print-build-logs
```

See [contributor checks](MAINTENANCE.md#contributor-checks) for prerequisites and [benchmarks](MAINTENANCE.md#performance) for JSON reports. Run Python with assertions enabled. The benchmark prepares up to 500 tabs in batches and reports setup time separately. Omit `--smoke` to run the full Waterfox UI suite. Run `./tests/sine-installer.ps1` on Windows in Windows PowerShell or PowerShell 7. See the [GitHub Actions workflows](.github/workflows) for the Nix build checks and browser version used in CI.

## Architecture

### CSS layer

`chrome/userChrome.css` is the entry point — it imports the browser UI stylesheets and applies global font/body rules. Load order matters: `defaults.css` must come before `config.css` (user overrides).

All theming flows through CSS custom properties prefixed `--tf-*`, defined in `chrome/defaults.css`. The checked-in `chrome/config.css` imports this fork's `preset.css` for browser UI. Users can edit their installed copy to override those variables. Reference `--tf-*` variables or the browser's theme variables for colors.

CSS file responsibilities:
- `defaults.css` — canonical `--tf-*` variable definitions and their defaults
- `overwrites.css` — Firefox internal style resets
- `navbar.css`, `urlbar.css`, `sidebar.css`, `tabs.css`, `findbar.css`, `menus.css`, `browser.css` — per-component styles
- `icons.css` — icon overrides (references SVGs in `chrome/icons/`)
- `content/newtab.css`, `content/about.css` → loaded into `userContent.css` followed by `defaults.css` and `content-config.css`. Keep legacy `config.css` out of this import chain because personal UI selectors may be unscoped.

### Nix layer

The flake exposes two delivery mechanisms:

**home-manager module** (`nix/modules/home-manager.nix`):
- Copies `chrome/` directory into the Firefox profile via `home.file`
- Generates `config.css` and about-scoped `content-config.css` from `textfox.configCss`
- Injects `user.js` prefs via `programs.firefox.profiles.<name>.extraConfig`

**NixOS module** (`nix/modules/nixos.nix`):
- Uses `wrapTextfox` (`nix/pkgs/wrapTextfox.nix`) to wrap the Firefox binary
- `wrapTextfox` generates a single concatenated `userChrome.css` and `userContent.css` at build time (no `@import`, all CSS inlined), then installs them via an autoconfig script that runs on Firefox startup and copies files from the Nix store to the profile's `chrome/` dir
- Each bundle carries a SHA-256 header covering its body. AutoConfig checks both destinations, preserves edited files, reserves missing files exclusively and publishes through safe output streams. Retry requires both a pending directory and the exact placeholder comment. Empty files and edits retire stale markers and block the update. Both streams are staged before publication, with best-effort rollback for a failed second publication and a pair marker for retries. Firefox restarts after successful changes. An unchanged digest skips the rewrite even if the store path changes.

All Nix option definitions live in `nix/modules/options.nix` and are shared by both modules. The `textfox.configCss` (read-only) attribute assembles the final CSS string from all structured options.

### Key design constraints

- No hard-coded colors anywhere in CSS — theme colors come from Firefox's LWT variables or user's `config.css`
- Home Manager and the NixOS wrapper use generated `config.css` in place of the fork preset.
- Icon logic (`shyfox.*` prefs) is inherited from ShyFox; the same `about:config` keys apply

### Keeping CSS and Nix in sync

Adding or renaming a `--tf-*` variable requires changes in three places:

1. `chrome/defaults.css` — add the variable with its default value
2. `nix/modules/options.nix` — add a corresponding `mkOption` under `options.textfox.config`
3. `nix/modules/options.nix` `configCss` string — wire the new option into the generated `:root { }` block

Home Manager and the NixOS bundle insert `configCss` at the respective configuration imports. The wrapper appends extra user CSS last. If a variable exists in `defaults.css` but not in `configCss`, Nix users can't configure it and the default will always win over their `textfox.config.*` settings.
