# CLAUDE.md

This file provides guidance for working in this repository.

## What this is

Textfox is a Gecko userChrome CSS theme for TUI enthusiasts. This fork adds Waterfox styling and optional JavaScript for the local Sine mod. It includes Bash and PowerShell installers and a Nix flake.

## Commands

**Nix formatting (CI enforced):**
```sh
nix run nixpkgs#nixfmt-tree        # format all Nix files
nix run nixpkgs#nixfmt-tree -- --check  # check only (what CI runs)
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
node --test tests/nix-profile.test.mjs
python3 tests/waterfox-chrome.py --smoke /path/to/waterfox
python3 tests/nix-profile-gecko.py /path/to/firefox
```

Omit `--smoke` to run the full Waterfox UI suite. Run `./tests/sine-installer.ps1` on Windows in Windows PowerShell or PowerShell 7. See the [GitHub Actions workflows](.github/workflows) for the Nix build checks and browser version used in CI.

## Architecture

### CSS layer

`chrome/userChrome.css` is the entry point — it `@import`s every other CSS file and applies global font/body rules. Load order matters: `defaults.css` must come before `config.css` (user overrides).

All theming flows through CSS custom properties prefixed `--tf-*`, defined in `chrome/defaults.css`. The checked-in `chrome/config.css` is this fork's preset. Users can edit their installed copy to override those variables. Reference `--tf-*` variables or the browser's theme variables for colors.

CSS file responsibilities:
- `defaults.css` — canonical `--tf-*` variable definitions and their defaults
- `overwrites.css` — Firefox internal style resets
- `navbar.css`, `urlbar.css`, `sidebar.css`, `tabs.css`, `findbar.css`, `menus.css`, `browser.css` — per-component styles
- `icons.css` — icon overrides (references SVGs in `chrome/icons/`)
- `content/newtab.css`, `content/about.css` → loaded into `userContent.css`

### Nix layer

The flake exposes two delivery mechanisms:

**home-manager module** (`nix/modules/home-manager.nix`):
- Copies `chrome/` directory into the Firefox profile via `home.file`
- Writes a generated `config.css` (from `textfox.configCss`) into `chrome/config.css`
- Injects `user.js` prefs via `programs.firefox.profiles.<name>.extraConfig`

**NixOS module** (`nix/modules/nixos.nix`):
- Uses `wrapTextfox` (`nix/pkgs/wrapTextfox.nix`) to wrap the Firefox binary
- `wrapTextfox` generates a single concatenated `userChrome.css` and `userContent.css` at build time (no `@import`, all CSS inlined), then installs them via an autoconfig script that runs on Firefox startup and copies files from the Nix store to the profile's `chrome/` dir
- Hash-file mechanism detects when the Nix store path changes and restarts Firefox to apply updates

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

The `configCss` read-only option is what home-manager writes as `config.css` and what `wrapTextfox` appends last. If a variable exists in `defaults.css` but not in `configCss`, Nix users can't configure it and the default will always win over their `textfox.config.*` settings.
