#!/bin/bash
# usage: ./build.sh   (builds part.yaml in this folder with Jig; every attempt is kept in attempts/)
cd "$(dirname "$0")"
N=$(printf "%02d" $(( $(ls attempts | grep -c '\.yaml$') + 1 )))
cp part.yaml "attempts/$N.yaml" || exit 1
"@JIG@" build part.yaml | tee "attempts/$N.json"
