#!/usr/bin/env bash
set -eu
here="$(dirname "$0")"
for f in robot-notes.md cad-measurements.json; do cp "$here/../../fixtures/$f" .; done
