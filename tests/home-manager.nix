# Build the real Home Manager file tree without activating a user profile.
let
  textfox = builtins.getFlake (toString ../.);
  hm = builtins.getFlake "github:nix-community/home-manager/6480d7d8533b88c78cc6dcda395ab89cd546e450";
  pkgs = textfox.inputs.nixpkgs.legacyPackages.${builtins.currentSystem};
  areaColors = {
    background = "Canvas";
    text = "CanvasText";
  };
  home = hm.lib.homeManagerConfiguration {
    inherit pkgs;
    modules = [
      textfox.homeManagerModules.default
      {
        home = {
          username = "tester";
          homeDirectory = "/home/tester";
          stateVersion = "26.05";
          fileOverlapResolution = "error";
        };
        programs.firefox = {
          configPath = ".test-firefox";
          profiles = {
            work = {
              path = "abc.work";
              userChrome = "/* custom chrome */";
              userContent = ../chrome/content/about.css;
            };
            plain.id = 1;
            other.id = 2;
          };
        };
        textfox = {
          enable = true;
          config.density = "comfortable";
          config.newtabLogo = "Olá \"CSS\"\\logo\r\nABC\n123\r F";
          config.icons = {
            toolbar.extensions.enable = true;
            context.extensions.enable = true;
            context.firefox.enable = true;
          };
          config.tabs.vertical.enable = false;
          config.tabs.horizontal.enable = true;
          config.colors = {
            menu = areaColors;
            sidebar = areaColors;
            statusbar = areaColors;
          };
          profiles = [
            "work"
            "plain"
          ];
        };
      }
    ];
  };
in
assert builtins.any (
  warning: pkgs.lib.hasInfix "textfox.config.tabs.vertical.enable" warning
) home.config.warnings;
pkgs.runCommand "textfox-home-manager-profiles" { } ''
  cd "${home.config.home-files}/.test-firefox"
  test ! -e work/chrome
  test ! -e other/chrome
  # With optional values enabled, the generated CSS must cover every public variable.
  variables() {
    grep -oE -- '--tf-[a-z0-9-]+:' "$1" | sort -u
  }
  variables "${../chrome}/defaults.css" > "$TMPDIR/expected"
  for profile in abc.work plain; do
    variables "$profile/chrome/config.css" > "$TMPDIR/actual"
    diff -u "$TMPDIR/expected" "$TMPDIR/actual"
    variables "$profile/chrome/content-config.css" > "$TMPDIR/content"
    diff -u "$TMPDIR/expected" "$TMPDIR/content"
    grep -Fx '@-moz-document url-prefix("about:") {' "$profile/chrome/content-config.css"
    for entry in userChrome userContent; do
      cmp "$profile/chrome/textfox-$entry.css" "${../chrome}/$entry.css"
      head -n1 "$profile/chrome/$entry.css" | grep -Fx "@import url(\"textfox-$entry.css\");"
    done
    grep -F -- '--tf-density: 1.25;' "$profile/chrome/config.css"
    grep -F -- '--tf-newtab-logo: "Olá \"CSS\"\\logo\A ABC\A 123\A  F";' "$profile/chrome/config.css"
    grep -Fx '@-moz-document url-prefix("chrome:"), url-prefix("about:") {' "$profile/chrome/config.css"
    for pref in ext.mono.toolbar.icons ext.mono.context.icons context.menu.icons; do
      grep -F "user_pref(\"shyfox.enable.$pref\", true);" "$profile/user.js"
    done
    grep -F -- '--tf-menu-background: Canvas;' "$profile/chrome/config.css"
    grep -F -- '--tf-menu-text: CanvasText;' "$profile/chrome/config.css"
    tail -n +2 "${../chrome}/required-files.txt" | while IFS= read -r asset; do
      test -s "$profile/chrome/$asset"
    done
  done
  for entry in userChrome userContent; do
    tail -n1 "abc.work/chrome/$entry.css" | grep -Fx "@import url(\"profile-$entry.css\");"
    test "$(wc -l < "plain/chrome/$entry.css")" -eq 1
  done
  grep -Fx '/* custom chrome */' abc.work/chrome/profile-userChrome.css
  cmp abc.work/chrome/profile-userContent.css "${../chrome/content/about.css}"
  touch "$out"
''
