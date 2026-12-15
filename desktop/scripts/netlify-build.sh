#!/usr/bin/env bash
# Netlify build script for the Flutter web build.
# Installs the Flutter SDK (not included in Netlify's build image) from the official
# release archive and builds the web app.
set -euo pipefail

FLUTTER_CHANNEL="${FLUTTER_CHANNEL:-stable}"
FLUTTER_PARENT="${FLUTTER_PARENT:-$HOME/.flutter-sdk}"
FLUTTER_HOME="$FLUTTER_PARENT/flutter"
RELEASES_BASE="https://storage.googleapis.com/flutter_infra_release/releases"
RELEASE_INFO="$FLUTTER_PARENT/release.json"

if [ ! -x "$FLUTTER_HOME/bin/flutter" ]; then
  echo "Looking up the latest Flutter $FLUTTER_CHANNEL release"
  mkdir -p "$FLUTTER_PARENT"
  curl -fsSL "$RELEASES_BASE/releases_linux.json" | node -e '
    let s = ""; process.stdin.on("data", d => s += d).on("end", () => {
      const j = JSON.parse(s);
      const hash = j.current_release[process.argv[1]];
      const rel = j.releases.find(r => r.hash === hash);
      if (!rel) { console.error("release not found"); process.exit(1); }
      process.stdout.write(JSON.stringify(rel));
    });' "$FLUTTER_CHANNEL" > "$RELEASE_INFO"
  ARCHIVE_PATH="$(node -p 'require(process.argv[1]).archive' "$RELEASE_INFO")"
  echo "Downloading $ARCHIVE_PATH"
  curl -fsSL "$RELEASES_BASE/$ARCHIVE_PATH" | tar -xJ -C "$FLUTTER_PARENT"
fi
export PATH="$FLUTTER_HOME/bin:$PATH"

# Flutter works out its own version with git commands. Where git is restricted
# (or reports "dubious ownership"), it falls back to "0.0.0-unknown", and
# dependency resolution then fails. Flutter caches its version in
# bin/cache/flutter.version.json, so fill in the real values from the release
# metadata whenever they're missing.
fix_flutter_version() {
  local version_file="$FLUTTER_HOME/bin/cache/flutter.version.json"
  [ -f "$version_file" ] && [ -f "$RELEASE_INFO" ] || return 0
  node -e '
    const fs = require("fs");
    const [file, infoFile] = process.argv.slice(1);
    const v = JSON.parse(fs.readFileSync(file, "utf8"));
    if (v.frameworkVersion && v.frameworkVersion !== "0.0.0-unknown") process.exit(0);
    const rel = JSON.parse(fs.readFileSync(infoFile, "utf8"));
    Object.assign(v, {
      frameworkVersion: rel.version,
      flutterVersion: rel.version,
      channel: rel.channel,
      repositoryUrl: "https://github.com/flutter/flutter.git",
      frameworkRevision: rel.hash,
      frameworkCommitDate: rel.release_date,
    });
    if (rel.dart_sdk_version) v.dartSdkVersion = rel.dart_sdk_version;
    fs.writeFileSync(file, JSON.stringify(v, null, 2));
    console.log("Set Flutter version info to " + rel.version + " (" + rel.channel + ")");
  ' "$version_file" "$RELEASE_INFO"
}

# The first run builds the Flutter tool and writes the version file.
flutter config --no-analytics --enable-web >/dev/null
fix_flutter_version
flutter --version

# The project was created as a desktop client and has no web/ platform folder.
# Generate it at build time if it is missing (existing files are never overwritten).
if [ ! -f web/index.html ]; then
  echo "web/ platform folder missing, generating it"
  flutter create . --platforms=web --project-name rx_team_hr
fi

flutter pub get
flutter build web --release
