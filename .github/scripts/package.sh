#!/usr/bin/env bash
# Build the extension package with the given version stamped into its manifest.
#   package.sh <version> <output-zip>
# Stages src/factory/ plus LICENSE, replaces the repository's placeholder
# version "0.0.0" in the staged manifest and zips the result. The working tree is
# never modified.
set -euo pipefail

fail() {
  echo "error: $*" >&2
  exit 1
}

[[ $# -eq 2 ]] || fail "usage: package.sh <version> <output-zip>"
version=$1
output=$2

script_dir=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
root=$(cd "$script_dir/../.." && pwd)
bash "$script_dir/version.sh" validate "$version"

stage=$(mktemp -d)
trap 'rm -rf "$stage"' EXIT
cp -R "$root/src/factory/." "$stage/"
cp "$root/LICENSE" "$stage/LICENSE"

manifest="$stage/extension.yml"
count=$(tr -d '\r' <"$manifest" | grep -c '^  version: "0\.0\.0"$' || true)
[[ "$count" -eq 1 ]] || fail "src/factory/extension.yml must contain exactly one '  version: \"0.0.0\"' line (found $count)"
sed -i "s/^  version: \"0\.0\.0\"\(\r\{0,1\}\)$/  version: \"$version\"\1/" "$manifest"

mkdir -p "$(dirname "$output")"
output_dir=$(cd "$(dirname "$output")" && pwd)
output_path="$output_dir/$(basename "$output")"
rm -f "$output_path"
# Ignore bytecode created by the test run and default options from ZIP and ZIPOPT.
(cd "$stage" && env -u ZIP -u ZIPOPT zip -qr "$output_path" . -x '*/__pycache__/*' '*.pyc')
echo "Packaged speckit-factory $version into $output_path"
