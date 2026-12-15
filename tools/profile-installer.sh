#!/usr/bin/env bash
set -euo pipefail

repo=$(CDPATH= cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)
operation=$1
shift

fail() {
  printf '%s\n' "$*" >&2
  exit 1
}

path_exists() {
  [[ -e "$1" || -L "$1" ]]
}

if [[ $# -gt 1 ]]; then
  fail "Provide one browser profile directory."
fi
if [[ $# -eq 1 ]]; then
  selected=$1
else
  read -r -p 'Path to browser profile: ' selected || exit 1
fi
case "$selected" in
  "~") selected=$HOME ;;
  "~/"*) selected=$HOME/${selected:2} ;;
esac
[[ -n "$selected" ]] || fail "The profile path is empty."
profile=$(CDPATH= cd -- "$selected" && pwd -P) || fail "Profile directory not found: $selected"
chrome="$profile/chrome"
package="$chrome/textfox"
marker="textfox profile installer"

if ! path_exists "$chrome"; then
  if [[ "$operation" == uninstall ]]; then
    printf 'No managed textfox package in %s\n' "$profile"
    exit 0
  fi
  mkdir -- "$chrome"
fi
[[ -d "$chrome" && ! -L "$chrome" ]] || fail "Expected a regular chrome directory: $chrome"

lock="$chrome/.textfox-profile-lock"
# A unique owner directory lets only one contender retire a dead process.
# Refuse unknown locks and permission errors instead of guessing ownership.
if ! mkdir -- "$lock" 2>/dev/null; then
  [[ -d "$lock" && ! -L "$lock" ]] || fail "Invalid profile lock: $lock"
  owners=("$lock"/owner-*)
  [[ ${#owners[@]} == 1 && -d ${owners[0]} && ! -L ${owners[0]} &&
     ${owners[0]##*/} =~ ^owner-([1-9][0-9]{0,8})-[0-9]+$ ]] || fail "Check unknown lock at $lock"
  pid=${BASH_REMATCH[1]}
  if reason=$(LC_ALL=C kill -0 "$pid" 2>&1) || [[ $reason != *"No such process"* ]]; then
    fail "Cannot reserve profile. Check installer PID $pid at $lock"
  fi
  rmdir -- "${owners[0]}" && rmdir -- "$lock" && mkdir -- "$lock" || fail "Profile lock changed: $lock"
fi
owner="$lock/owner-$$-$RANDOM"
mkdir -- "$owner"

archive=""
saved=()
published=()
saved_count=0
published_count=0

active_path() {
  case "$1" in
    user.js) printf '%s\n' "$profile/user.js" ;;
    *) printf '%s\n' "$chrome/$1" ;;
  esac
}

move_without_replace() {
  local source=$1 target=$2
  if path_exists "$target"; then
    printf 'Destination already exists: %s\n' "$target" >&2
    return 1
  fi
  # All moves keep the basename. Passing the parent prevents mv from
  # nesting the source inside a directory that appeared at the target.
  mv -n -- "$source" "${target%/*}/" || return 1
  if path_exists "$source"; then
    printf 'Could not move %s to %s\n' "$source" "$target" >&2
    return 1
  fi
}

finish() {
  local result=$? i name recovery_failed=0
  if [[ -n "$archive" ]]; then
    if (( result != 0 )); then
      for ((i = published_count - 1; i >= 0; i--)); do
        name=${published[i]}
        if ! path_exists "$pending/$name"; then
          move_without_replace "$(active_path "$name")" "$pending/$name" || recovery_failed=1
        fi
      done
      for ((i = saved_count - 1; i >= 0; i--)); do
        name=${saved[i]}
        if path_exists "$previous/$name"; then
          move_without_replace "$previous/$name" "$(active_path "$name")" || recovery_failed=1
        fi
      done
      if (( recovery_failed )); then
        printf 'Automatic recovery was incomplete. Review files in %s\n' "$archive" >&2
      fi
    fi
    if (( ! recovery_failed )) && [[ -d "$archive/.in-progress" ]]; then
      rmdir -- "$archive/.in-progress" || result=1
    fi
    rmdir -- "$pending" "$previous" "$archive" 2>/dev/null || true
    if [[ -d "$archive" ]]; then printf 'Files saved in %s\n' "$archive"; fi
  fi
  rmdir -- "$owner" "$lock" 2>/dev/null || true
  return "$result"
}
trap finish EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

write_entry_point() {
  printf '/* %s */\n@import url("textfox/%s");\n' "$marker" "$1"
}

is_owned_entry_point() {
  local path="$chrome/$1"
  [[ -f "$path" && ! -L "$path" ]] && cmp -s "$path" <(write_entry_point "$1")
}

backups="$chrome/textfox-backups"
if path_exists "$backups" && [[ ! -d "$backups" || -L "$backups" ]]; then
  fail "Expected a regular backup directory: $backups"
fi

# SIGKILL and power loss bypass EXIT. Only restore missing destinations from
# a marked transaction. A published package wins over its archived predecessor.
resume_interrupted() {
  local run=$1 old="$1/previous" name target
  [[ ${run##*/} =~ ^[0-9]{8}-[0-9]{6}\.[a-zA-Z0-9]{8}$ &&
     -d "$run" && ! -L "$run" && -d "$old" && ! -L "$old" &&
     -d "$run/.in-progress" && ! -L "$run/.in-progress" ]] || fail "Check incomplete backup: $run"
  if path_exists "$old/textfox"; then
    [[ -d "$old/textfox" && ! -L "$old/textfox" && -f "$old/textfox/.textfox-managed" &&
       ! -L "$old/textfox/.textfox-managed" ]] &&
      grep -Fqx "$marker" "$old/textfox/.textfox-managed" || fail "Check archived package: $run"
    if ! path_exists "$package"; then
      move_without_replace "$old/textfox" "$package"
    elif [[ ! -f "$package/.textfox-managed" || -L "$package" || -L "$package/.textfox-managed" ]] ||
        ! grep -Fqx "$marker" "$package/.textfox-managed"; then
      fail "Package conflict during recovery: $run"
    fi
  fi
  for name in userChrome.css userContent.css user.js; do
    if path_exists "$old/$name"; then
      [[ -f "$old/$name" && ! -L "$old/$name" ]] || fail "Check archived file: $old/$name"
      if [[ "$name" == user.js ]]; then
        [[ -d "$package" && ! -L "$package" && -f "$package/.textfox-user.js" && ! -L "$package/.textfox-user.js" ]] &&
          cmp -s "$old/$name" "$package/.textfox-user.js" || fail "Unverified preferences in $run"
      else
        cmp -s "$old/$name" <(write_entry_point "$name") || fail "Unverified stylesheet in $run"
      fi
      target=$(active_path "$name")
      move_without_replace "$old/$name" "$target" || fail "Recovery conflict: $target. Check $run"
    fi
  done
  rmdir -- "$run/.in-progress"
  printf 'Recovered interrupted transaction in %s\n' "$run"
}

for record in "$backups"/*/.in-progress; do
  if path_exists "$record"; then resume_interrupted "${record%/*}"; fi
done

managed=false
if path_exists "$package"; then
  if [[ -d "$package" && ! -L "$package" && -f "$package/.textfox-managed" && ! -L "$package/.textfox-managed" ]] &&
      grep -Fqx "$marker" "$package/.textfox-managed"; then
    managed=true
  else
    fail "The package path is already in use: $package"
  fi
fi

if [[ "$operation" == uninstall ]]; then
  if ! $managed; then
    printf 'No managed textfox package in %s. See the README for older installations.\n' "$profile"
    exit 0
  fi
else
  for name in userChrome.css userContent.css; do
    if path_exists "$chrome/$name"; then
      if ! $managed; then
        fail "Existing stylesheet kept: $chrome/$name. See the README before migrating."
      fi
      if ! is_owned_entry_point "$name"; then
        printf 'Keeping the edited stylesheet: %s\n' "$chrome/$name"
      fi
    fi
  done
fi

mkdir -p -- "$backups"
archive=$(mktemp -d "$backups/$(date +%Y%m%d-%H%M%S).XXXXXXXX")
pending="$archive/pending"
previous="$archive/previous"
mkdir -- "$pending" "$previous" "$archive/.in-progress"

save_active() {
  local name=$1
  # Record the move before invoking mv, as a signal can arrive as it exits.
  saved[saved_count]=$name
  ((saved_count += 1))
  move_without_replace "$(active_path "$name")" "$previous/$name"
}

publish() {
  local name=$1
  published[published_count]=$name
  ((published_count += 1))
  move_without_replace "$pending/$name" "$(active_path "$name")"
}

sha256_stream() {
  if command -v sha256sum >/dev/null; then
    sha256sum
  elif command -v shasum >/dev/null; then
    shasum -a 256
  else
    return 1
  fi
}

config_is_unmodified() {
  local config="$package/config.css" baseline="$package/.textfox-default-config.css" digest
  [[ -f "$config" && ! -L "$config" ]] || return 1
  if path_exists "$baseline"; then
    [[ -f "$baseline" && ! -L "$baseline" ]] && cmp -s "$baseline" "$config"
    return
  fi

  # Managed releases before baselines shipped two defaults (0781c3c and
  # b5652e7). Match only those exact bytes, with either Git checkout EOL.
  digest=$(sha256_stream < "$config") || return 1
  case "${digest%% *}" in
    1bcaee64f8e64944f7bb26d0e000e7e3124f02fb4d0048e913a8db866c103c5f|113742c58271d2e7378ba9040cf8e1a732c7ca3b8759c837e0ba448d66a03cac) return 0 ;;
    f30b83488f9bc7fb9115f4c36e4cdb659a629505ec96ea3f6fec38419e3555c8|cd992a14491780f9a462fa627d56595e820949e2a99fc983ac34efab337072cc) return 0 ;;
    *) return 1 ;;
  esac
}

publish_removal() {
  local name
  for name in userChrome.css userContent.css; do
    if is_owned_entry_point "$name"; then
      save_active "$name"
    elif path_exists "$chrome/$name"; then
      printf 'Keeping the edited stylesheet: %s\n' "$chrome/$name"
    fi
  done
  if [[ -f "$profile/user.js" && ! -L "$profile/user.js" &&
        -f "$package/.textfox-user.js" && ! -L "$package/.textfox-user.js" ]] &&
      cmp -s "$profile/user.js" "$package/.textfox-user.js"; then
    save_active user.js
  fi
  save_active textfox
  printf 'textfox removed from %s\n' "$profile"
}

if [[ "$operation" == uninstall ]]; then
  publish_removal
  exit 0
fi

# Check the distributed files before restoring any personal overrides.
validate_package() {
  # Generated by tools/release.py --inventory. Bind this installer to the full path list.
  local inventory_sha256=cfeb8cd1d719d3c4948b79319d77e7abd343fb04928303c44a0f4576b66ea04e
  local package_path='^((content|icons)/)?[a-zA-Z0-9_-][a-zA-Z0-9_.-]*$'
  local digest canonical=''
  local dir=$1 list="$1/required-files.txt" count name file seen=0 previous='' LC_ALL=C
  local subdir
  for subdir in "$dir" "$dir/content" "$dir/icons"; do
    [[ -d "$subdir" && ! -L "$subdir" ]] || fail "Expected package directory: $subdir"
  done
  package_files=()
  [[ -f "$list" && ! -L "$list" && -s "$list" ]] || fail "Missing required-files.txt"
  {
    IFS= read -r count || fail "Invalid required-files.txt"
    count=${count%$'\r'}
    [[ $count =~ ^[1-9][0-9]*$ ]] || fail "Invalid required-files.txt count"
    canonical="$count"$'\n'
    while IFS= read -r name || [[ -n "$name" ]]; do
      name=${name%$'\r'}
      [[ $name =~ $package_path ]] || fail "Invalid package path: $name"
      [[ $name > $previous && $name != required-files.txt ]] || fail "Invalid required-files.txt order: $name"
      previous=$name
      canonical+="$name"$'\n'
      file="$dir/$name"
      [[ -f "$file" && ! -L "$file" && -s "$file" ]] || fail "Missing or empty package file: $name"
      package_files+=("$name")
      ((seen += 1))
    done
  } < "$list"
  [[ $seen == "$count" ]] || fail "Incomplete required-files.txt"
  digest=$(printf '%s' "$canonical" | sha256_stream) || fail "Cannot verify required-files.txt: need sha256sum or shasum"
  [[ ${digest%% *} == "$inventory_sha256" ]] || fail "Wrong required-files.txt for this installer"
}

prepare_package() {
  local source="$repo/chrome" target="$pending/textfox" folder name
  local -a package_files batch
  # validate_package fills package_files from the same bytes it checks.
  validate_package "$source"
  mkdir -- "$target" "$target/content" "$target/icons"
  cp -P -- "$source/required-files.txt" "$target/"
  # Batch per directory for portable cp without recursion or GNU --parents.
  for folder in . content icons; do
    batch=()
    for name in "${package_files[@]}"; do
      if [[ "$folder" == . && "$name" != */* || "$name" == "$folder/"* ]]; then
        batch+=("$source/$name")
      fi
    done
    if (( ${#batch[@]} )); then cp -P -- "${batch[@]}" "$target/$folder/"; fi
  done
  validate_package "$pending/textfox"
  printf '%s\n' "$marker" > "$pending/textfox/.textfox-managed"
  cp -- "$pending/textfox/config.css" "$pending/textfox/.textfox-default-config.css"
  if $managed && path_exists "$package/config.css" && ! config_is_unmodified; then
    cp -P -- "$package/config.css" "$pending/textfox/config.css"
    if ! path_exists "$package/content-config.css"; then
      printf 'Kept config.css. Copy personal about-page variables into the scoped block in content-config.css.\n'
    fi
  fi
  if $managed && path_exists "$package/content-config.css"; then
    [[ -f "$package/content-config.css" && ! -L "$package/content-config.css" ]] || fail "Expected regular content-config.css"
    cp -- "$package/content-config.css" "$pending/textfox/content-config.css"
  fi
}

prepare_entry_points() {
  local name
  for name in userChrome.css userContent.css; do
    if ! path_exists "$chrome/$name"; then
      write_entry_point "$name" > "$pending/$name"
    fi
  done
}

prepare_preferences() {
  local answer
  if [[ -f "$package/.textfox-user.js" && ! -L "$package/.textfox-user.js" ]]; then
    cp -- "$package/.textfox-user.js" "$pending/textfox/.textfox-user.js"
  fi
  if ! path_exists "$profile/user.js"; then
    read -r -p 'Install the textfox user.js file? (y/N): ' answer || answer=n
    if [[ "$answer" == [Yy]* ]]; then
      [[ -f "$repo/user.js" && ! -L "$repo/user.js" && -s "$repo/user.js" ]] || fail "Missing or empty user.js"
      cp -- "$repo/user.js" "$pending/user.js"
      # Check the staged defaults, never interpret or rewrite a user's existing file.
      awk -F '"' '
        # The distributed format allows blank lines and whole-line // comments.
        /^[[:space:]]*($|\/\/)/ { next }
        /\/\*|\*\// { invalid = 1; next }
        /^[[:space:]]*user_pref[[:space:]]*\([[:space:]]*"[^"]+"[[:space:]]*,/ {
          enabled[$2] = ($3 ~ /^[[:space:]]*,[[:space:]]*true[[:space:]]*\)[[:space:]]*;[[:space:]]*$/)
        }
        END {
          exit invalid || !(enabled["toolkit.legacyUserProfileCustomizations.stylesheets"] &&
                 enabled["svg.context-properties.content.enabled"] &&
                 enabled["layout.css.has-selector.enabled"])
        }
      ' "$pending/user.js" || fail "Invalid bundled preferences in user.js"
      cp -- "$pending/user.js" "$pending/textfox/.textfox-user.js"
    fi
  fi
}

publish_install() {
  local name
  if $managed; then save_active textfox; fi
  publish textfox
  for name in userChrome.css userContent.css user.js; do
    if [[ -f "$pending/$name" ]]; then publish "$name"; fi
  done
  printf 'textfox installed in %s\n' "$profile"
}

prepare_package
prepare_entry_points
prepare_preferences
publish_install
