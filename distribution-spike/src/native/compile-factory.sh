#!/usr/bin/env bash
set -euo pipefail

sdk=$1
triple=$2
source=$3
output=$4
mkdir -p "$output"
sdk_path=$(xcrun --sdk "$sdk" --show-sdk-path)
xcrun --sdk "$sdk" swiftc -target "$triple" -sdk "$sdk_path" -swift-version 5 \
  -module-name AdaptiveGlassEffect -parse-as-library -O -emit-object \
  "$source" -o "$output/GlassEffect.o"
ZERO_AR_DATE=1 xcrun --sdk "$sdk" libtool -static -o "$output/libAdaptiveGlassEffect.a" "$output/GlassEffect.o"
cat > "$output/GlassEffect.def" <<EOF
language = Objective-C
package = moe.rinn.adaptiveglass.distribution.interop
headerFilter = GlassEffectFactory.h **/GlassEffectFactory.h
staticLibraries = libAdaptiveGlassEffect.a
libraryPaths = "$output"
EOF
