# RIN-53 revision-3 evidence — rebase onto RIN-52 main and P2-2 retry guard

This is the **integration-after-rebase revision** requested in the 2026-12-23 review
([Linear comment 73f128b3](https://linear.app/rinncode/issue/RIN-53#comment-73f128b3-0e98-4556-a7c1-499d00384a01)).
Review base was `494b95203f57500ec828703def6ac468e11886cc`; actual main is
**`4017759af71b1af10999e543ec4210b451e0f139`** (RIN-52 Android glass navigation merged).
The branch was rebased (19 rewritten commits) with no conflict and preserves every
RIN-52 increment. The only code change in the rebased commit is the P2-2 test-only guard.

**Code-tested commit:** `5d473b1eaf723417e6950edfee064c48f4255974`
(parent `25d6f0e`; docs/evidence commit follows). Previous RIN-52 baseline
`9efe4721c4f9b4bea2c10665019f96a92b262bd9`.

## Integration preservation checks

- `origin/main` `4017759af71b1af10999e543ec4210b451e0f139` is an ancestor of `5d473b1`.
- Main's RIN-52 delta from the old baseline: **340 files, +27,395 / −3**. All 340 paths
  exist; **0** of them differ from main in the rebased branch except the shared
  `docs/development.md`.
- `docs/development.md` was merged additively: RIN-52 content is exactly main's content and
  the RIN-53 paragraph is appended; no ours/theirs overwrite.
- `git diff origin/main 5d473b1`: **89 files, +17,477 / −5** (RIN-53 changes including its
  retained evidence; no RIN-52 file is modified outside the shared doc).
- No public API/ABI file differs from main (`*.api`/ABI filenames: empty diff). No ABI dump
  regeneration, dependency, toolchain or deployment-target change.
- Local post-rebase run: `.\gradlew.bat :sample:testAndroidHostTest --console=plain` →
  `BUILD SUCCESSFUL in 50s` (23 tasks, includes RIN-52 host tests and RIN-53 probe tests).

## P2-2 minimal test revision

The swipe retry now uses an explicit `NativeSwipeOutcome` from
`waitForNativeSwipeOutcome(_:timeout:)` in `AppleNavigationHostTests.swift`:

- `Home` on any read, including just after the timeout, is immediate `.popped` success and
  stops the gesture loop.
- Only an explicitly observed `Detail` back-button title that is stable through the
  confirmation interval can return `.didNotPop` and permit another gesture.
- A missing/unexpected title is never used to retry; it gets a short confirmation window,
  then fails the test without another swipe.
- After `.didNotPop` the test settles 0.5 s and reads the native title again before the
  next gesture: a late `Home` succeeds; a non-`Detail` result fails without another swipe.

Rerun evidence (automatic, new HEAD):
- iOS 26.4.1 light main test: `edge swipe before ... label=Detail` → attempt 1
  (dx 0.01, hold 0.05 s) → `attempts=1 nativePopConfirmed=true`.
- iOS 17.5 legacy main test: attempt 1 → `confirmed not popped (native back button
  label=Detail stable); retrying` → attempt 2 (dx 0.0, hold 0.15 s) →
  `attempts=2 nativePopConfirmed=true`.
Raw logs: `ios26.4-simulator/action-logs/full-main-test-action-log.txt` and
`ios17.5-simulator/action-logs/full-main-test-action-log.txt`.

## Final code-commit CI (automatic; no manual dispatch/rerun)

- push **Build samples** [51250153594](https://github.com/RinnMoe/AdaptiveGlass/actions/runs/51250153594):
  Android / iOS Device / iOS Simulator all success
  (sim 158307300277, device 158307300790, android 158307300774).
- pull_request **Build samples** [51250159625](https://github.com/RinnMoe/AdaptiveGlass/actions/runs/51250159625):
  all three jobs success (sim 158307320666, device 158307320715, android 158307320230).
- PR **External distribution experiment** [51250159640](https://github.com/RinnMoe/AdaptiveGlass/actions/runs/51250159640): success.
- iOS 26.4.1 Simulator light **16/16** (4 `AppleNavigationHostTests`, including P2-1
  regressions; 51–118 s each), iOS 17.5 legacy **7/7**, dark 4/4, legacy dark 2/2.
  Android includes full public ABI baseline + negative drift gate.
- The older fce44d2 / 698eebc evidence remains valid and is reused for unchanged surfaces;
  this run re-ran the suite automatically on the new rebased head.

## Files

- [provenance.json](provenance.json): main/previous/code SHAs, job ids, artifact digests,
  integration counts, evidence hashes; [SHA256SUMS.txt](SHA256SUMS.txt): checksums.
- `ios26.4-simulator/action-logs/`: full main test log (P2-2), the two P2-1 regression
  action logs; `ios17.5-simulator/action-logs/`: full legacy main test log.
- `logs/`: `ios26.4-simulator-light.log`, `ios17.5-simulator-legacy.log`, compact dark-suite
  summaries, `new-test-summary.txt`, `toolchain.txt` (Gradle-embedded Kotlin 2.3.20; project
  version directory stays 2.4.21).
- Artifact digest `ios-evidence-Simulator` = `sha256:f2e4c2430c7d3d000b006bebf4326d89fe6500a4ed6f95f965b0959f6ecfe950`;
  `AdaptiveGlass-simulator-arm64.zip` SHA-256 =
  `0ea9b9ed6940e5ab9488800b7f1d38f1146815c2c1895328a30a2824429424ed`.
- Previous raw evidence is retained under [revision-2](../revision-2/README.md) and the
  [original evidence index](../README.md); no old provenance SHA was regenerated or lost.
