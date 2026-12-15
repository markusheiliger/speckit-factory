#!/usr/bin/env bash
# Version helpers for the release workflow.
#   version.sh validate <v>      exit non-zero unless <v> is major.minor.build
#   version.sh next-minor <v>    print major.(minor+1).0
#   version.sh packaged <zip>    print extension.version from extension.yml inside <zip>
set -euo pipefail

fail() {
  echo "error: $*" >&2
  exit 1
}

validate() {
  [[ "${1-}" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] || fail "invalid version '${1-}' (expected major.minor.build, for example 0.1.0)"
}

[[ $# -eq 2 ]] || fail "usage: version.sh validate|next-minor|packaged <argument>"

case "$1" in
  validate)
    validate "$2"
    ;;
  next-minor)
    validate "$2"
    IFS=. read -r major minor _ <<<"$2"
    echo "$((10#$major)).$((10#$minor + 1)).0"
    ;;
  packaged)
    [[ -f "$2" ]] || fail "package '$2' not found"
    # Info-ZIP reads default options from UNZIP and UNZIPOPT; never inherit them.
    version=$(env -u UNZIP -u UNZIPOPT unzip -p "$2" extension.yml | sed -n 's/^  version: "\([^"]*\)"\r\{0,1\}$/\1/p')
    [[ -n "$version" ]] || fail "no extension version found in $2"
    echo "$version"
    ;;
  *)
    fail "unknown command '$1' (expected validate, next-minor or packaged)"
    ;;
esac
