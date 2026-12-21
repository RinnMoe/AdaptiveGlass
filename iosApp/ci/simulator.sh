#!/usr/bin/env bash
set -euo pipefail

evidence="$PWD/ios-evidence"
mkdir -p "$evidence"

./gradlew :sample:linkDebugFrameworkIosSimulatorArm64 \
  :sample:dependencies --configuration iosSimulatorArm64CompileKlibraries --console=plain \
  2>&1 | tee "$evidence/kotlin-simulator.log"

framework=sample/build/bin/iosSimulatorArm64/debugFramework/AdaptiveGlassSample.framework/AdaptiveGlassSample
{
  if xcrun ar -t "$framework" | grep -Fx 'libicu.icudtl_dat.o'; then
    xcrun ar -p "$framework" libicu.icudtl_dat.o > "$evidence/icu-data.tmp"
    xcrun vtool -show-build "$evidence/icu-data.tmp" || xcrun otool -l "$evidence/icu-data.tmp"
    rm "$evidence/icu-data.tmp"
  else
    echo 'ICU member not found in the Kotlin framework archive'
  fi
} | tee "$evidence/icu-minimum.txt"

legacy_requested=${LEGACY_RUNTIME:-}
if [[ "$legacy_requested" == "none" ]]; then
  legacy_requested=""
elif [[ -n "$legacy_requested" ]]; then
  xcodebuild -downloadPlatform iOS -buildVersion "$legacy_requested" \
    2>&1 | tee "$evidence/legacy-download.txt" || true
fi
xcrun simctl list -j runtimes available > "$evidence/runtimes.json"
runtimes=$(python3 - "$evidence/runtimes.json" "$legacy_requested" <<'PY'
import json
import sys

with open(sys.argv[1]) as source:
    runtimes = json.load(source)["runtimes"]
ios = [r for r in runtimes if r["isAvailable"] and ".iOS-" in r["identifier"]]
current = next(r for r in ios if r["identifier"].endswith(".iOS-26-4"))
print(current["identifier"])
legacy = [r for r in ios if (17, 5) <= tuple(map(int, r["version"].split("."))) < (26,)
          and (not sys.argv[2] or r["version"] == sys.argv[2])]
if legacy:
    print(min(legacy, key=lambda r: tuple(map(int, r["version"].split("."))))["identifier"])
PY
)
current=$(head -n 1 <<< "$runtimes")
legacy=$(sed -n '2p' <<< "$runtimes")
udid=$(xcrun simctl create "AdaptiveGlass 26.4" com.apple.CoreSimulator.SimDeviceType.iPhone-17 "$current")
trap 'xcrun simctl shutdown "$udid" || true' EXIT

xcrun simctl boot "$udid"
xcrun simctl bootstatus "$udid" -b
xcrun simctl ui "$udid" appearance light

xcodebuild -project iosApp/AdaptiveGlass.xcodeproj -scheme AdaptiveGlass \
  -configuration Debug -derivedDataPath iosApp/build \
  -destination "platform=iOS Simulator,id=$udid" build-for-testing \
  2>&1 | tee "$evidence/simulator-build.log"
test_run=$(find iosApp/build/Build/Products -maxdepth 1 -name '*.xctestrun' -print -quit)
test -n "$test_run"
test "$(plutil -extract MinimumOSVersion raw -o - \
  iosApp/build/Build/Products/Debug-iphonesimulator/AdaptiveGlass.app/Info.plist)" = 17.5
test "$(plutil -extract CADisableMinimumFrameDurationOnPhone raw -expect bool -o - \
  iosApp/build/Build/Products/Debug-iphonesimulator/AdaptiveGlass.app/Info.plist)" = true

run_xctest() {
  local name=$1
  shift
  xcodebuild -xctestrun "$test_run" -destination "platform=iOS Simulator,id=$udid,arch=arm64" \
    -destination-timeout 120 -parallel-testing-enabled NO -resultBundlePath "$evidence/$name.xcresult" \
    "$@" test-without-building 2>&1 | tee "$evidence/$name.log"
}

run_tests() {
  local name=$1
  shift
  local code=0
  run_xctest "$name" "$@" || code=$?
  # The sample previously lost all concrete Simulator destinations before
  # XCTest began. Retry only this discovery failure on the same device.
  if [[ $code -eq 70 ]] && grep -Fq 'Unable to find a device matching the provided destination specifier' "$evidence/$name.log" \
    && ! grep -Eq '^Test (Suite|Case).*started' "$evidence/$name.log"; then
    xcrun simctl list devices booted | tee "$evidence/$name-destinations.txt"
    xcrun simctl bootstatus "$udid" -b || return "$code"
    name="$name-retry"
    code=0
    run_xctest "$name" "$@" || code=$?
  fi
  if [[ -d "$evidence/$name.xcresult" ]]; then
    mkdir -p "$evidence/$name-images"
    xcrun xcresulttool export attachments --path "$evidence/$name.xcresult" \
      --output-path "$evidence/$name-images" || true
  fi
  xcrun simctl spawn "$udid" log show --last 20m --info --style compact \
    --predicate 'process == "AdaptiveGlass" OR (process == "SpringBoard" AND eventMessage CONTAINS "moe.rinn.adaptiveglass.sample.ios")' \
    > "$evidence/$name-runtime.log" || true
  find "$HOME/Library/Logs/DiagnosticReports" -name 'AdaptiveGlass*.ips' -type f \
    -exec cp {} "$evidence/" \; 2>/dev/null || true
  return "$code"
}

result=0
run_tests simulator-light -skip-testing:AdaptiveGlassUITests/ShowcaseTests/testShowcaseDarkAppearance || result=$?
xcrun simctl ui "$udid" appearance dark
run_tests simulator-dark -only-testing:AdaptiveGlassUITests/GlassProbeTests/testSampling \
  -only-testing:AdaptiveGlassUITests/GlassProbeTests/testNativeReference \
  -only-testing:AdaptiveGlassUITests/GlassSurfaceTests/testSurfaceOverlay \
  -only-testing:AdaptiveGlassUITests/ShowcaseTests/testShowcaseDarkAppearance || result=$?

if [[ -z "$legacy" ]]; then
  echo "Requested legacy runtime (${legacy_requested:-any pre-iOS 26}) is unavailable." | tee "$evidence/legacy.txt"
  if [[ -n "$legacy_requested" && $result -eq 0 ]]; then
    result=1
  fi
else
  xcrun simctl shutdown "$udid"
  udid=$(xcrun simctl create "AdaptiveGlass legacy" com.apple.CoreSimulator.SimDeviceType.iPhone-13 "$legacy")
  xcrun simctl boot "$udid"
  xcrun simctl bootstatus "$udid" -b
  xcrun simctl ui "$udid" appearance light
  run_tests simulator-legacy -only-testing:AdaptiveGlassUITests/ShowcaseTests/testShowcaseLightAndInteractions \
    -only-testing:AdaptiveGlassUITests/GlassSurfaceTests/testSurfaceOverlay \
    -only-testing:AdaptiveGlassUITests/ToolbarFabTests/testToolbarFab \
    -only-testing:AdaptiveGlassUITests/GlassContainerTests/testContainerFusion \
    -only-testing:AdaptiveGlassUITests/G2RegressionTests/testG2Regression \
    -only-testing:AdaptiveGlassUITests/AppleNavigationHostTests/testAppleNavigationHost \
    -only-testing:AdaptiveGlassUITests/AppleNavigationHostTests/testAppleNavigationRestoresStateAcrossRelaunch || result=$?
  xcrun simctl ui "$udid" appearance dark
  run_tests simulator-legacy-dark -only-testing:AdaptiveGlassUITests/ShowcaseTests/testShowcaseDarkAppearance \
    -only-testing:AdaptiveGlassUITests/GlassSurfaceTests/testSurfaceOverlay || result=$?
fi
exit "$result"
