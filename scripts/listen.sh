#!/bin/bash
set -euo pipefail

root="$(cd "$(dirname "$0")/.." && pwd)"
build="$HOME/Library/Application Support/Dialektlyssnaren"
app="$build/Dialektlyssnaren.app"
executable="$app/Contents/MacOS/Dialektlyssnaren"
project_path="$app/Contents/Resources/ProjectPath"
sources=("$root"/app/*.swift)

case "${1:-}" in
    ""|--self-test) ;;
    *) echo "Användning: bash scripts/listen.sh [--self-test]" >&2; exit 2 ;;
esac
if [[ ! -x "$root/.venv/bin/python" ]]; then
    echo "Projektets .venv saknas. Se docs/TRAINING_PILOT.md." >&2
    exit 1
fi

rebuild=false
if [[ ! -x "$executable" || ! -f "$project_path" || "$(cat "$project_path")" != "$root" ]]; then
    rebuild=true
fi
for source in "${sources[@]}" "$root/app/Info.plist" "$0"; do
    if [[ "$source" -nt "$executable" ]]; then rebuild=true; fi
done
if "$rebuild"; then
    mkdir -p "$build"
    stage="$(mktemp -d "${TMPDIR:-/tmp}/dialect-listener.XXXXXXXX")"
    trap 'rm -rf "$stage"' EXIT
    staged_app="$stage/Dialektlyssnaren.app"
    mkdir -p "$staged_app/Contents/MacOS" "$staged_app/Contents/Resources"
    cp -X "$root/app/Info.plist" "$staged_app/Contents/Info.plist"
    printf '%s' "$root" > "$staged_app/Contents/Resources/ProjectPath"
    xcrun swiftc -O -module-cache-path "$stage/module-cache" \
        -target "$(uname -m)-apple-macos14.2" "${sources[@]}" \
        -o "$staged_app/Contents/MacOS/Dialektlyssnaren"
    codesign --force --sign - "$staged_app"
    if [[ -d "$app" ]]; then mv "$app" "$stage/previous.app"; fi
    mv "$staged_app" "$app"
fi

if [[ "${1:-}" == --self-test ]]; then
    "$executable" --self-test
else
    open "$app"
fi
