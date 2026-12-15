#!/usr/bin/env bash
# Builds the Flutter web app on Netlify, where the Flutter SDK is not preinstalled.
set -euo pipefail

FLUTTER_CHANNEL="${FLUTTER_CHANNEL:-stable}"
FLUTTER_HOME="${FLUTTER_HOME:-$HOME/flutter}"
FLUTTER_BASE_URL="https://storage.googleapis.com/flutter_infra_release/releases"
RELEASE_INFO="$FLUTTER_HOME/.netlify-release.json"

if [ ! -x "$FLUTTER_HOME/bin/flutter" ] || [ ! -f "$RELEASE_INFO" ]; then
  # Look up the release (latest on the channel, or a pinned FLUTTER_ARCHIVE).
  RELEASE_JSON="$(curl -fsSL "$FLUTTER_BASE_URL/releases_linux.json" | python3 -c '
import json, sys
d = json.load(sys.stdin)
channel, pinned = sys.argv[1], sys.argv[2]
if pinned:
    r = next(r for r in d["releases"] if r["archive"] == pinned)
else:
    h = d["current_release"][channel]
    r = next(r for r in d["releases"] if r["hash"] == h)
print(json.dumps(r))
' "$FLUTTER_CHANNEL" "${FLUTTER_ARCHIVE:-}")"
  ARCHIVE="$(python3 -c 'import json,sys; print(json.loads(sys.argv[1])["archive"])' "$RELEASE_JSON")"

  echo "Installing Flutter from $ARCHIVE into $FLUTTER_HOME"
  mkdir -p "$(dirname "$FLUTTER_HOME")"
  TMP_DIR="$(mktemp -d)"
  curl -fsSL "$FLUTTER_BASE_URL/$ARCHIVE" | tar -xJ -C "$TMP_DIR"
  rm -rf "$FLUTTER_HOME"
  mv "$TMP_DIR/flutter" "$FLUTTER_HOME"
  rm -rf "$TMP_DIR"

  # Flutter's version is recorded in bin/cache/flutter.version.json (see
  # write_version_file below) so it does not have to be derived with git
  # commands, which may be restricted in the build environment.
  printf '%s' "$RELEASE_JSON" > "$RELEASE_INFO"
fi

export PATH="$FLUTTER_HOME/bin:$PATH"
export CI=true

# Write the framework version details from the release metadata.
write_version_file() {
  python3 - "$FLUTTER_HOME" "$RELEASE_INFO" <<'PY'
import json, os, sys
root, info_path = sys.argv[1], sys.argv[2]
info = json.load(open(info_path))
path = os.path.join(root, "bin", "cache", "flutter.version.json")
data = {}
if os.path.exists(path):
    try:
        data = json.load(open(path))
    except ValueError:
        data = {}
stamp = {}
stamp_path = os.path.join(root, "bin", "cache", "engine_stamp.json")
if os.path.exists(stamp_path):
    try:
        stamp = json.load(open(stamp_path))
    except ValueError:
        stamp = {}
version = info["version"].lstrip("v")
data.update({
    "frameworkVersion": version,
    "flutterVersion": version,
    "channel": info.get("channel", "stable"),
    "repositoryUrl": "https://github.com/flutter/flutter.git",
    "frameworkRevision": info["hash"],
    "frameworkCommitDate": info.get("release_date", "1970-01-01 00:00:00.000"),
})
data.setdefault("engineRevision", stamp.get("git_revision", info["hash"]))
data.setdefault("dartSdkVersion", info.get("dart_sdk_version", "unknown"))
data.setdefault("devToolsVersion", "unknown")
os.makedirs(os.path.dirname(path), exist_ok=True)
json.dump(data, open(path, "w"), indent=2)
PY
}

write_version_file
# First run downloads the Dart SDK/engine; re-apply version info afterwards.
flutter config --no-analytics --enable-web >/dev/null
write_version_file
flutter --version

# The repository only contains the app sources; generate the web platform
# scaffolding (web/index.html, manifest, icons) only if it is missing.
if [ ! -f web/index.html ]; then
  flutter create --platforms=web --project-name rx_team_hr .
fi

flutter pub get
flutter build web --release
