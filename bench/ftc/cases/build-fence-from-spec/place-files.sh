#!/usr/bin/env bash
set -eu
here="$(dirname "$0")"
for f in approved-plan-fence.md; do cp "$here/../../fixtures/$f" .; done
