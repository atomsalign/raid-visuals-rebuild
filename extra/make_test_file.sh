#!/bin/bash
# Puts new designs in a test file for the test mode of the program, so testers see them before they are in a release.
# usage: ./build.sh first, then: extra/make_test_file.sh FOLDER dist/test-NAME.mpq
#
# FOLDER has test.txt, the models in Spells, their pictures in Spells (512 wide) and the sharp ones in Spells1024.
# test.txt starts with a title. Every other line is a design: name | model, for example: Blue ring | Spells\BlueRing.m2
# Testers add the file with "Add a test file", or drop it on the window. It never goes into a release.
set -euo pipefail
HERE=$(cd "$(dirname "$0")/.." && pwd); FROM=$(realpath "$1"); TO=$(realpath -m "$2"); T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
cp -r "$FROM/." "$T/"; mv "$T/test.txt" "$T.txt"
while IFS='|' read -r name model; do model=$(echo "${model:-}" | tr -d '\r' | sed 's/^ *//;s/ *$//;s#\\#/#g'); [ -z "$model" ] || [ -f "$T/$model" ] || { echo "$model is not in $FROM" >&2; exit 1; }; done < "$T.txt"
"$HERE/work/mkassets" "$TO" "$T" "$T.txt" test.txt; rm -f "$T.txt"; echo "$TO"
