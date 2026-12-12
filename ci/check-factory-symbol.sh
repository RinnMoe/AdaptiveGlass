#!/usr/bin/env bash
set -euo pipefail

app=$1
report=$2
name=$(basename "$app" .app)
for binary in "$app/$name" "$app/$name.debug.dylib"; do
  if [[ -f "$binary" ]]; then
    xcrun nm -m "$binary" | awk '/_OBJC_CLASS_[$]_AGGlassEffectFactory$/ && !/undefined/'
  fi
done | tee "$report"
test "$(wc -l < "$report" | tr -d ' ')" = 1
