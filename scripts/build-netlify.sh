#!/usr/bin/env bash
set -euo pipefail

flutter_version="3.29.3"
flutter_dir="${HOME}/.cache/flutter-${flutter_version}"

if [[ ! -x "${flutter_dir}/bin/flutter" ]]; then
  mkdir -p "${flutter_dir}"
  curl --fail --location --retry 3 \
    "https://storage.googleapis.com/flutter_infra_release/releases/stable/linux/flutter_linux_${flutter_version}-stable.tar.xz" \
    | tar -xJ --strip-components=1 -C "${flutter_dir}"
fi

export PATH="${flutter_dir}/bin:${PATH}"
flutter --version
cd desktop
flutter pub get
dart format --output=none --set-exit-if-changed lib test
flutter test
flutter analyze --no-fatal-infos --no-fatal-warnings
flutter build web --release
