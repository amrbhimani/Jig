#!/usr/bin/env bash
set -eu
here="$(dirname "$0")"
for f in robot-notes.md cad-measurements.json plan-v3.md; do cp "$here/../../fixtures/$f" .; done
