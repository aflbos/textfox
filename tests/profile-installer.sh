#!/usr/bin/env bash
set -euo pipefail

repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)
temp=$(cd -- "${TMPDIR:-/tmp}" && pwd -P)
root=$(mktemp -d "$temp/textfox-profile-test.XXXXXXXX")
root=$(cd -- "$root" && pwd -P)
case "$root" in
  "$temp"/textfox-profile-test.*) trap 'rm -rf -- "$root"' EXIT ;;
  *) printf 'Invalid fixture path: %s\n' "$root" >&2; exit 1 ;;
esac

install() {
  printf '%s\n' "${2:-n}" | bash "$repo/tf-install.sh" "$1" >/dev/null
}

uninstall() {
  bash "$repo/tf-uninstall.sh" "$1" </dev/null >/dev/null
}

check() {
  if ! "$@"; then
    printf 'Assertion failed in %s: %s\n' "$scenario" "$*" >&2
    exit 1
  fi
}

scenario="Install alongside existing chrome assets"
profile="$root/profile [with spaces]"
mkdir -p "$profile/chrome/sine-mods/other"
printf 'custom\n' > "$profile/chrome/custom.css"
printf 'other mod\n' > "$profile/chrome/sine-mods/other/theme.json"
printf 'my preferences\n' > "$profile/user.js"
check install "$profile" y
check grep -qx custom "$profile/chrome/custom.css"
check grep -qx 'other mod' "$profile/chrome/sine-mods/other/theme.json"
check grep -qx 'my preferences' "$profile/user.js"
check grep -Fqx '@import url("textfox/userChrome.css");' "$profile/chrome/userChrome.css"
check grep -Fqx '@import url("textfox/userContent.css");' "$profile/chrome/userContent.css"
check test -f "$profile/chrome/textfox/icons/tab.svg"
check test -s "$profile/chrome/textfox/preset.css"
check test -s "$profile/chrome/textfox/content-config.css"
printf 'PASS %s\n' "$scenario"

scenario="Update preserves custom configuration and archives the old package"
printf 'my config\n' > "$profile/chrome/textfox/config.css"
printf '/* personal about overrides */\n' >> "$profile/chrome/textfox/content-config.css"
printf 'previous package\n' > "$profile/chrome/textfox/old-marker"
check install "$profile"
check grep -qx 'my config' "$profile/chrome/textfox/config.css"
check grep -Fq 'personal about overrides' "$profile/chrome/textfox/content-config.css"
check test ! -e "$profile/chrome/textfox/old-marker"
old_marker=$(find "$profile/chrome/textfox-backups" -name old-marker -type f)
check grep -qx 'previous package' "$old_marker"
printf 'PASS %s\n' "$scenario"

scenario="Reinstalling an older package restores its CSS and keeps both overrides"
previous="$root/previous"
mkdir -p "$previous/tools"
cp -R "$repo/chrome" "$repo/user.js" "$repo/tf-install.sh" "$previous/"
cp "$repo/tools/profile-installer.sh" "$previous/tools/"
printf '/* previous */\n' > "$previous/chrome/preset.css"
(repo="$previous"; check install "$profile")
check grep -Fqx '/* previous */' "$profile/chrome/textfox/preset.css"
check grep -qx 'my config' "$profile/chrome/textfox/config.css"
check grep -Fq 'personal about overrides' "$profile/chrome/textfox/content-config.css"
check install "$profile"
check cmp "$repo/chrome/preset.css" "$profile/chrome/textfox/preset.css"
printf 'PASS %s\n' "$scenario"

scenario="Uninstall preserves unrelated files and edited entry points"
printf '/* custom rule */\n' >> "$profile/chrome/userChrome.css"
check uninstall "$profile"
check test ! -e "$profile/chrome/textfox"
check test ! -e "$profile/chrome/userContent.css"
check grep -Fqx '/* custom rule */' "$profile/chrome/userChrome.css"
check grep -qx custom "$profile/chrome/custom.css"
check grep -qx 'other mod' "$profile/chrome/sine-mods/other/theme.json"
check grep -qx 'my preferences' "$profile/user.js"
check uninstall "$profile"
printf 'PASS %s\n' "$scenario"

scenario="Abort installation if a current entry point belongs to the user"
profile="$root/personal"
mkdir -p "$profile/chrome"
printf '/* existing stylesheet */\n' > "$profile/chrome/userChrome.css"
if install "$profile" 2>/dev/null; then
  printf 'Unexpected install success on a conflict\n' >&2
  exit 1
fi
check grep -Fqx '/* existing stylesheet */' "$profile/chrome/userChrome.css"
check test ! -e "$profile/chrome/textfox"
check test ! -e "$profile/chrome/userContent.css"
printf 'PASS %s\n' "$scenario"

scenario="Uninstall preserves a legacy profile without ownership records"
profile="$root/legacy"
mkdir -p "$profile/chrome/sine-mods"
cp "$repo/chrome/userChrome.css" "$profile/chrome/userChrome.css"
printf 'other\n' > "$profile/chrome/sine-mods/mods.json"
check uninstall "$profile"
check cmp -s "$repo/chrome/userChrome.css" "$profile/chrome/userChrome.css"
check grep -qx other "$profile/chrome/sine-mods/mods.json"
printf 'PASS %s\n' "$scenario"

scenario="Uninstall removes untouched preferences installed by the script"
profile="$root/owned-prefs"
mkdir -p "$profile"
check install "$profile" y
check cmp -s "$repo/user.js" "$profile/user.js"
check uninstall "$profile"
check test ! -e "$profile/user.js"
printf 'PASS %s\n' "$scenario"

scenario="Uninstall preserves installed preferences that were edited later"
profile="$root/edited-prefs"
mkdir -p "$profile"
check install "$profile" y
printf '\n// other preference\n' >> "$profile/user.js"
check install "$profile"
check uninstall "$profile"
check grep -Fqx '// other preference' "$profile/user.js"
printf 'PASS %s\n' "$scenario"

scenario="A failed package move restores the previous installation"
profile="$root/rollback"
mkdir -p "$profile"
check install "$profile"
printf 'previous package\n' > "$profile/chrome/textfox/old-marker"

# Fail the first move into the active package path, after the old package moved out.
mock_bin="$root/mock-bin"
mkdir "$mock_bin"
cat > "$mock_bin/mv" <<'EOF'
#!/usr/bin/env bash
source=${@: -2:1}
target=${!#}
if [[ "$target" == */ ]]; then target+="${source##*/}"; fi
if [[ -n "${CONFLICT_TARGET:-}" && "$target" == "$CONFLICT_TARGET" ]]; then
  mkdir -- "$target"
  printf 'other writer\n' > "$target/keep"
fi
if [[ -n "${INTERRUPT_FROM:-}" && "$source" == "$INTERRUPT_FROM" && ! -e "$FAIL_MARKER" ]]; then
  "$REAL_MV" "$@" || exit $?
  printf 'interrupted\n' > "$FAIL_MARKER"
  kill -"${INTERRUPT_SIGNAL:-TERM}" "$PPID"
  exit 0
fi
if [[ "$target" == "${FAIL_TARGET:-}" && ! -e "$FAIL_MARKER" ]]; then
  printf 'failed\n' > "$FAIL_MARKER"
  exit 1
fi
exec "$REAL_MV" "$@"
EOF
chmod +x "$mock_bin/mv"
if REAL_MV="$(command -v mv)" FAIL_TARGET="$profile/chrome/textfox" FAIL_MARKER="$root/move-failed" \
    PATH="$mock_bin:$PATH" install "$profile"; then
  printf 'Unexpected success despite failed publish\n' >&2
  exit 1
fi
check test -f "$root/move-failed"
check grep -qx 'previous package' "$profile/chrome/textfox/old-marker"
check grep -Fqx '@import url("textfox/userChrome.css");' "$profile/chrome/userChrome.css"
check test ! -e "$profile/chrome/.textfox-profile-lock"
printf 'PASS %s\n' "$scenario"

scenario="An interruption after moving a package out restores the old package"
profile="$root/interrupted"
mkdir -p "$profile"
check install "$profile"
printf 'previous package\n' > "$profile/chrome/textfox/old-marker"
if REAL_MV="$(command -v mv)" INTERRUPT_FROM="$profile/chrome/textfox" FAIL_MARKER="$root/interrupted-marker" \
    PATH="$mock_bin:$PATH" install "$profile"; then
  printf 'Unexpected success despite signal\n' >&2
  exit 1
fi
check test -f "$root/interrupted-marker"
check grep -qx 'previous package' "$profile/chrome/textfox/old-marker"
check test ! -e "$profile/chrome/.textfox-profile-lock"
printf 'PASS %s\n' "$scenario"

scenario="SIGKILL after moving the package recovers edits on retry"
profile="$root/abrupt"
mkdir -p "$profile"
check install "$profile"
printf 'personal edit\n' > "$profile/chrome/textfox/config.css"
if REAL_MV="$(command -v mv)" INTERRUPT_FROM="$profile/chrome/textfox" INTERRUPT_SIGNAL=KILL \
    FAIL_MARKER="$root/killed" PATH="$mock_bin:$PATH" install "$profile"; then
  printf 'Unexpected success despite SIGKILL\n' >&2
  exit 1
fi
check test -f "$root/killed"
check test ! -e "$profile/chrome/textfox"
check install "$profile"
check grep -qx 'personal edit' "$profile/chrome/textfox/config.css"
check test ! -e "$profile/chrome/.textfox-profile-lock"
printf 'PASS %s\n' "$scenario"

scenario="Live installer lock is preserved"
lock="$profile/chrome/.textfox-profile-lock"
mkdir -p "$lock/owner-$$-123"
if install "$profile" 2>/dev/null; then exit 1; fi
check test -d "$lock/owner-$$-123"
rmdir "$lock/owner-$$-123" "$lock"
printf 'PASS %s\n' "$scenario"

scenario="An entry point preset without a managed package stays unowned"
profile="$root/preset"
mkdir -p "$profile/chrome"
printf '/* textfox profile installer */\n@import url("textfox/userChrome.css");\n' > "$profile/chrome/userChrome.css"
if install "$profile" 2>/dev/null; then
  printf 'Unexpected install success on a preexisting entry point\n' >&2
  exit 1
fi
check uninstall "$profile"
check test -f "$profile/chrome/userChrome.css"
check test ! -e "$profile/chrome/textfox"
printf 'PASS %s\n' "$scenario"

scenario="A destination created before mv receives no files"
profile="$root/overlap"
mkdir -p "$profile"
if REAL_MV="$(command -v mv)" CONFLICT_TARGET="$profile/chrome/textfox" \
    PATH="$mock_bin:$PATH" install "$profile"; then
  printf 'Unexpected success on a concurrent destination conflict\n' >&2
  exit 1
fi
check grep -qx 'other writer' "$profile/chrome/textfox/keep"
check test ! -e "$profile/chrome/textfox/textfox"
check test ! -e "$profile/chrome/userChrome.css"
printf 'PASS %s\n' "$scenario"

scenario="Updates replace bundled configuration and retain edits across releases"
release="$root/release"
profile="$root/config-upgrade"
mkdir -p "$release/tools" "$profile"
cp -R "$repo/chrome" "$release/"
cp "$repo/tf-install.sh" "$repo/user.js" "$release/"
cp "$repo/tools/profile-installer.sh" "$release/tools/"
config="$profile/chrome/textfox/config.css"
printf '/* first release */\n' > "$release/chrome/config.css"
check bash "$release/tf-install.sh" "$profile" </dev/null
printf '/* second release */\n' > "$release/chrome/config.css"
check bash "$release/tf-install.sh" "$profile" </dev/null
check cmp -s "$config" "$release/chrome/config.css"
printf '/* personal edit */\n' >> "$config"
cp "$config" "$root/personal.css"
printf '/* third release */\n' > "$release/chrome/config.css"
check bash "$release/tf-install.sh" "$profile" </dev/null
check cmp -s "$config" "$root/personal.css"
check bash "$release/tf-install.sh" "$profile" </dev/null
check cmp -s "$config" "$root/personal.css"
printf 'PASS %s\n' "$scenario"

scenario="Only inventoried assets reach fresh and updated profiles"
extras="$root/extra-profile"
mkdir "$extras" "$release/chrome/unlisted"
for extra in notes.txt content/notes.txt icons/notes.svg unlisted/file.css .textfox-user.js; do
  printf 'not shipped\n' > "$release/chrome/$extra"
done
for stage in install update; do
  check bash "$release/tf-install.sh" "$extras" <<< n
  for extra in notes.txt content/notes.txt icons/notes.svg unlisted .textfox-user.js; do
    check test ! -e "$extras/chrome/textfox/$extra"
  done
  for asset in required-files.txt tabs.css icons/tab.svg content/about.css; do
    check cmp "$release/chrome/$asset" "$extras/chrome/textfox/$asset"
  done
done
printf 'PASS %s\n' "$scenario"

scenario="Incomplete updates leave the active package and both entry points unchanged"
cp -R "$profile/chrome/textfox" "$root/snapshot"
inventory="$release/chrome/required-files.txt"
cp "$inventory" "$root/inventory"
for first in animations.css browser.css; do
  printf '2\n%s\nanimations.css\n' "$first" > "$inventory"
  if bash "$release/tf-install.sh" "$profile" </dev/null >"$root/log" 2>&1; then
    printf 'Accepted invalid inventory\n' >&2
    exit 1
  fi
  check grep -Fq 'required-files.txt order' "$root/log"
  check diff -r "$root/snapshot" "$profile/chrome/textfox"
done
cp "$root/inventory" "$inventory"
for name in tabs.css userContent.css; do
  mv "$release/chrome/$name" "$root/saved"
  awk -v omit="$name" 'NR == 1 {print $1 - 1; next} {sub(/\r$/, "")} $0 != omit' "$root/inventory" > "$inventory"
  if bash "$release/tf-install.sh" "$profile" </dev/null >"$root/log" 2>&1; then
    printf 'Accepted inventory without %s\n' "$name" >&2
    exit 1
  fi
  check grep -Fq 'Wrong required-files.txt' "$root/log"
  check diff -r "$root/snapshot" "$profile/chrome/textfox"
  check grep -Fqx '@import url("textfox/userChrome.css");' "$profile/chrome/userChrome.css"
  check grep -Fqx '@import url("textfox/userContent.css");' "$profile/chrome/userContent.css"
  mv "$root/saved" "$release/chrome/$name"
done
cp "$root/inventory" "$inventory"
for name in tabs.css content/about.css icons/tab.svg; do
  file="$release/chrome/$name"
  mv "$file" "$root/saved"
  for condition in missing empty; do
    if [[ $condition == empty ]]; then : > "$file"; fi
    if bash "$release/tf-install.sh" "$profile" </dev/null >"$root/log" 2>&1; then
      printf 'Accepted %s %s\n' "$condition" "$name" >&2
      exit 1
    fi
    check grep -Fq "$name" "$root/log"
    check diff -r "$root/snapshot" "$profile/chrome/textfox"
    check grep -Fqx '@import url("textfox/userChrome.css");' "$profile/chrome/userChrome.css"
    check grep -Fqx '@import url("textfox/userContent.css");' "$profile/chrome/userContent.css"
  done
  mv "$root/saved" "$file"
done
printf 'PASS %s\n' "$scenario"

scenario="Unknown legacy configuration survives the first baseline and later updates"
rm -- "$profile/chrome/textfox/.textfox-default-config.css"
printf '/* older personal config */\n' > "$config"
cp "$config" "$root/legacy-personal.css"
check bash "$release/tf-install.sh" "$profile" </dev/null
check cmp -s "$config" "$root/legacy-personal.css"
check cmp -s "$profile/chrome/textfox/.textfox-default-config.css" "$release/chrome/config.css"
check bash "$release/tf-install.sh" "$profile" </dev/null
check cmp -s "$config" "$root/legacy-personal.css"
printf 'PASS %s\n' "$scenario"

scenario="Invalid optional preferences block publication only when requested"
fresh="$root/fresh"
mkdir "$fresh"
for invalid in empty missing incomplete disabled commented partial; do
  case "$invalid" in
    commented) { printf '/*\n'; cat "$repo/user.js"; printf '\n*/\n'; } > "$release/user.js" ;;
    partial) sed '/svg.context-properties/i\
/*
/svg.context-properties/a\
*/
' "$repo/user.js" > "$release/user.js" ;;
    empty) : > "$release/user.js" ;;
    missing) mv "$release/user.js" "$root/empty.js" ;;
    incomplete) grep -v 'svg.context-properties' "$repo/user.js" > "$release/user.js" ;;
    disabled) sed 's/true/false/g' "$repo/user.js" > "$release/user.js" ;;
  esac
  if bash "$release/tf-install.sh" "$fresh" <<< y >"$root/log" 2>&1; then
    printf 'Accepted %s user.js\n' "$invalid" >&2
    exit 1
  fi
  check grep -Fq user.js "$root/log"
  for file in user.js chrome/textfox chrome/userChrome.css chrome/userContent.css; do
    check test ! -e "$fresh/$file"
  done
done
check bash "$release/tf-install.sh" "$fresh" <<< n
check test ! -e "$fresh/user.js"
printf 'personal\n' > "$fresh/user.js"
check bash "$release/tf-install.sh" "$fresh" <<< y
check grep -Fxq personal "$fresh/user.js"
printf 'PASS %s\n' "$scenario"
