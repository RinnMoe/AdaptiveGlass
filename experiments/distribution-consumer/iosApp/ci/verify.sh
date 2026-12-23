#!/usr/bin/env bash
set -euo pipefail

evidence=$1
project=iosApp/DistributionConsumer.xcodeproj
scheme=DistributionConsumer
products=iosApp/build/Build/Products
mkdir -p "$evidence"

./gradlew :shared:compileCommonMainKotlinMetadata :shared:linkDebugFrameworkIosSimulatorArm64 :shared:linkDebugFrameworkIosArm64 \
  --console=plain 2>&1 | tee "$evidence/consumer-frameworks.txt"
for target in iosSimulatorArm64 iosArm64; do
  ./gradlew :shared:dependencies --configuration "${target}CompileKlibraries" --console=plain \
    | tee "$evidence/$target-dependencies.txt"
  ! grep -q FAILED "$evidence/$target-dependencies.txt"
  grep -F 'moe.rinn.adaptiveglass:adaptiveglass-core:0.0.0-rin67.1' "$evidence/$target-dependencies.txt"
  grep -F 'moe.rinn.adaptiveglass:adaptiveglass-material3:0.0.0-rin67.1' "$evidence/$target-dependencies.txt"
done

inspect() {
  local app=$1
  local platform=$2
  local binary="$app/DistributionConsumer"
  test "$(plutil -extract MinimumOSVersion raw -o - "$app/Info.plist")" = 17.5
  test "$(plutil -extract CADisableMinimumFrameDurationOnPhone raw -expect bool -o - "$app/Info.plist")" = true
  test "$(xcrun lipo -archs "$binary")" = arm64
  xcrun vtool -show-build "$binary" | tee "$evidence/$platform-macho.txt"
  grep -E "platform +$platform$" "$evidence/$platform-macho.txt"
  grep -E 'minos +17\.5$' "$evidence/$platform-macho.txt"
  xcrun nm -m "$binary" > "$evidence/$platform-symbols.txt"
  awk '/_OBJC_CLASS_[$]_UIGlassEffect[[:space:]]/' "$evidence/$platform-symbols.txt" \
    | tee "$evidence/$platform-glass-import.txt"
  test -s "$evidence/$platform-glass-import.txt"
  if grep -v 'weak external' "$evidence/$platform-glass-import.txt"; then
    echo 'Expected a weak import for the iOS 26-only class'
    return 1
  fi
  awk '/_OBJC_CLASS_[$]_AGGlassEffectFactory$/ && !/undefined/' "$evidence/$platform-symbols.txt" \
    > "$evidence/$platform-swift-factory.txt"
  test "$(wc -l < "$evidence/$platform-swift-factory.txt" | tr -d ' ')" = 1
}

xcodebuild -project "$project" -scheme "$scheme" -configuration Debug \
  -destination 'generic/platform=iOS' -derivedDataPath iosApp/build CODE_SIGNING_ALLOWED=NO build \
  2>&1 | tee "$evidence/device-build.txt"
inspect "$products/Debug-iphoneos/DistributionConsumer.app" IOS

if ! xcrun simctl list runtimes available | grep -Fq 'com.apple.CoreSimulator.SimRuntime.iOS-17-5'; then
  xcodebuild -downloadPlatform iOS -buildVersion 17.5 2>&1 | tee "$evidence/legacy-download.txt"
fi
xcrun simctl list runtimes available | tee "$evidence/runtimes.txt"
current=com.apple.CoreSimulator.SimRuntime.iOS-26-4
legacy=com.apple.CoreSimulator.SimRuntime.iOS-17-5
grep -F "$current" "$evidence/runtimes.txt"
grep -F "$legacy" "$evidence/runtimes.txt"
current_id=$(xcrun simctl create 'Distribution iOS 26' com.apple.CoreSimulator.SimDeviceType.iPhone-17 "$current")
legacy_id=$(xcrun simctl create 'Distribution iOS 17.5' com.apple.CoreSimulator.SimDeviceType.iPhone-13 "$legacy")
shutdown() {
  local udid=$1
  # Xcode may already have shut down a device after the test run.
  if xcrun simctl list devices booted | grep -F "($udid)" >/dev/null; then
    xcrun simctl shutdown "$udid"
  fi
}
trap 'shutdown "$current_id"; shutdown "$legacy_id"' EXIT

boot() {
  xcrun simctl boot "$1"
  xcrun simctl bootstatus "$1" -b
}

boot "$current_id"
xcodebuild -project "$project" -scheme "$scheme" -configuration Debug -derivedDataPath iosApp/build \
  -destination "platform=iOS Simulator,id=$current_id,arch=arm64" -destination-timeout 120 build-for-testing \
  2>&1 | tee "$evidence/simulator-build.txt"
inspect "$products/Debug-iphonesimulator/DistributionConsumer.app" IOSSIMULATOR
test_run=$(find "$products" -maxdepth 1 -name '*.xctestrun' -print -quit)
test -n "$test_run"

test_on() {
  local runtime=$1
  local udid=$2
  local material=$3
  local appearance=$4
  local test_case=$5
  local name="$runtime-$appearance"
  local result=0
  local test_suite="DistributionConsumerUITests/DistributionTests"

  xcrun simctl ui "$udid" appearance "$appearance"
  xcodebuild -xctestrun "$test_run" -destination "platform=iOS Simulator,id=$udid,arch=arm64" \
    -destination-timeout 120 -parallel-testing-enabled NO -only-testing:"$test_suite/$test_case" \
    -resultBundlePath "$evidence/$name.xcresult" test-without-building \
    2>&1 | tee "$evidence/$name-tests.txt" || result=$?
  if [[ -d "$evidence/$name.xcresult" ]]; then
    xcrun xcresulttool export attachments --path "$evidence/$name.xcresult" --output-path "$evidence/$name-images"
  fi
  xcrun simctl spawn "$udid" log show --last 15m --info --style compact \
    --predicate 'eventMessage CONTAINS "AdaptiveGlass distribution"' > "$evidence/$name-runtime.txt"
  test "$result" -eq 0
  grep -F 'Executed 1 test, with 0 failures' "$evidence/$name-tests.txt"
  for label in 'Glass +1' 'Add drop' 'GlassSurface'; do
    grep -F "AdaptiveGlass distribution factory: $material [$label] $appearance" "$evidence/$name-runtime.txt"
    if [[ "$appearance" == light ]]; then
      grep -F "AdaptiveGlass distribution probe released [$label]" "$evidence/$name-runtime.txt"
    fi
  done
}

test_runtime() {
  test_on "$1" "$2" "$3" light testGlassOverChangingComposeContent
  test_on "$1" "$2" "$3" dark testDarkAppearance
}

run_consumer_navigation_tests() {
  local runtime=$1
  local udid=$2
  local name="$runtime-consumer-navigation"
  local result=0
  local suite="DistributionConsumerUITests/ConsumerNavigationTests"

  xcrun simctl ui "$udid" appearance light
  xcodebuild -xctestrun "$test_run" -destination "platform=iOS Simulator,id=$udid,arch=arm64" \
    -destination-timeout 120 -parallel-testing-enabled NO \
    -only-testing:"$suite/testConsumerNavigationIntegration" \
    -only-testing:"$suite/testConsumerNavigationRestoresStateAcrossRelaunch" \
    -resultBundlePath "$evidence/$name.xcresult" test-without-building \
    2>&1 | tee "$evidence/$name-tests.txt" || result=$?
  if [[ -d "$evidence/$name.xcresult" ]]; then
    xcrun xcresulttool export attachments --path "$evidence/$name.xcresult" \
      --output-path "$evidence/$name-images" || true
  fi
  xcrun simctl spawn "$udid" log show --last 20m --info --style compact \
    --predicate 'process == "DistributionConsumer" OR eventMessage CONTAINS "ConsumerNativeNavigationHost"' \
    > "$evidence/$name-runtime.txt" || true
  test "$result" -eq 0
  grep -F 'Executed 2 tests, with 0 failures' "$evidence/$name-tests.txt"
}

test_runtime ios26 "$current_id" UIGlassEffect
run_consumer_navigation_tests ios26 "$current_id"
shutdown "$current_id"
boot "$legacy_id"
test_runtime ios17.5 "$legacy_id" UIBlurEffect
run_consumer_navigation_tests ios17.5 "$legacy_id"
