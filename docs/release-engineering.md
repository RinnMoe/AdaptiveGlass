# Release engineering, signing and SemVer policy

AdaptiveGlass has a local/staging release path only. **No workflow in this
repository uploads to Maven Central or another remote Maven repository, creates
a public release or tag, or stores a maintainer signing key.** A maintainer
staging rehearsal may use the real key from the process environment. Tagging
and upload remain separate maintainer-approved actions.

## Version source of truth and SemVer policy

- The checked-in version is `adaptiveglassVersion=0.1.0` in
  `gradle.properties`. Both publishable modules read that property. This is
  the maintainer-authorized preview candidate. The signed tag and GitHub
  prerelease exist. Maven Central upload is still pending.
- A dry-run/staging invocation may override it with
  `-PadaptiveglassVersion=<strict SemVer>` (the release script does this).
  This does **not** change the checked-in version or create a release.
- Versions must be strict SemVer 2.0.0. `python3 ci/check-release-policy.py
  classify <version>` reports `development` (`0.0.x`), `preview` (`0.x.y`),
  `prerelease` (`>=1.0.0-...`) or `stable`. Build metadata is not part of
  precedence.
- A version decision—including the current `0.1.0` preview or any later
  `1.0.0` stable proposal—is a maintainer decision, not something CI or
  release scripts may make. Public upload still requires the credentials
  checklist and an explicit publication approval.
- Public ABI is checked as an exact baseline. Before `1.0.0`, preview minor
  bumps may break ABI only with explicit updated dumps, manifest, API docs,
  release notes and migration notes. Patch/prerelease/graduation changes in
  the same `0.x` line must not break public ABI. For a stable line, breaking
  ABI changes require a major increment, compatible public additions require
  at least a minor increment, and patch releases must preserve ABI.

Run the executable policy for a proposed change:

```sh
python3 ci/check-release-policy.py classify 0.1.0
python3 ci/check-release-policy.py bump 0.1.0 0.1.1 --abi compatible
python3 ci/check-release-policy.py bump 0.1.0 0.2.0 --abi breaking
python3 ci/check-release-policy.py bump 1.2.3 2.0.0 --abi breaking
```

`--abi` is `none`, `compatible` (backward-compatible/additive only) or
`breaking`. The command is a policy check only; it never modifies the version.
The detailed baseline and intentional ABI update procedure are in
[public API and ABI freeze](public-api-freeze.md).

## Artifact identity, reproducibility and content audit

Maven coordinates are `moe.rinn.adaptiveglass:adaptiveglass-core:<version>`
and `moe.rinn.adaptiveglass:adaptiveglass-material3:<version>`. The root
publications carry Kotlin metadata JARs, sources, javadoc placeholder JARs,
license archives, POMs and Gradle Module Metadata; platform publications carry
Android AARs, arm64 iOS KLIBs (including the core cinterop KLIB with the
embedded Swift static archive) and matching javadoc placeholder JARs.
Android-only LiquidGlass dependencies never appear in root or Apple metadata.
The javadoc JARs exist so a later Maven Central upload can satisfy the
placeholder documentation requirement; they point at the repository docs and
are not a generated API manual.

The release dry-run performs all of the following:

1. Runs the Gradle wrapper clean build and publishes all selected variants to
   a **filesystem** Maven repository only.
2. Requires Gradle signing (`-PreleaseSigningRequired=true`) and produces
   detached OpenPGP `.asc` signatures for POMs, module metadata, JAR/AAR/KLIB,
   sources, javadoc placeholders, license ZIPs and Kotlin tooling metadata.
3. Runs `ci/audit-publication.py`: POM metadata/license/SCM identity,
   dependency isolation, Android manifest `minSdk 24` and AAR
   `minCompileSdk 37`, JAR and `-licenses.zip` legal files, exact upstream
   LICENSE/NOTICE bytes, javadoc placeholder JARs, Apple KLIB cinterop
   archive (`arm64`, `minos 17.5`, single `AGGlassEffectFactory`, weak
   `UIGlassEffect`), and workspace-path leakage checks.
4. Imports only the signing public key into a separate temporary keyring and
   requires a valid OpenPGP signature for every payload and no missing or
   orphan `.asc` files.
5. Writes `release-manifest.json` (artifact path, payload SHA-256/size,
   signature SHA-256/size, signer fingerprint, origin, commit/version) plus
   `signing-public-key.asc`, `publish.log` and `audit.log`. The private key,
   passphrase and secret environment values are never written to evidence.

The dry-run signs with a throwaway Ed25519 key generated in a temporary
GnuPG home and deletes it after the run. Its fingerprint and evidence are
marked `ephemeral-dry-run-not-for-release`; **never treat that signature as a
release signature**. `--mode staging` instead requires the real key from the
process environment, but still only writes to the caller's local directory.

`ci/verify-reproducible-publication.py` compares two independent clean local
publications. It compares every published payload—POM, Gradle module
metadata, main/sources/javadoc JAR, AAR, KLIB, license ZIP and Kotlin tooling
metadata—byte-for-byte, and fails on any missing, extra or changed file.
OpenPGP `.asc` files and `maven-metadata.xml` are excluded because signatures
contain a signing time and repository metadata contains `lastUpdated`;
checksum sidecars and metadata XML are likewise not payloads. Signatures are
verified independently rather than compared. `clean`, no shared build cache
and the same pinned toolchain are required for the comparison to be
meaningful.

**Reproducibility scope:** byte equality is verified between clean builds on
the same operating system with the same pinned toolchain and line-ending
environment (twice on Ubuntu and twice on macOS in CI; additionally two clean
Windows checkouts at different paths matched for Android). Generated POM/GMM
and sources/license archives can differ between Windows CRLF and Unix LF
line-ending modes, so the comparison is **not** a cross-OS byte-identity
claim. A production staging/upload must use the same approved OS/toolchain
environment as the verified staging build and publish the exact verified
bytes.

## Local dry-run (no real secrets)

From a clean worktree using the pinned JDK 21 and Android SDK:

```sh
python3 ci/check-public-api.py check
python3 ci/check-public-api.py self-test
python3 -m unittest discover -s ci -p 'test_*.py' -v

scratch="$(mktemp -d)"
GPG_BIN="$(command -v gpg)" python3 ci/release-dry-run.py --mode dry-run --targets android \
  --repository "$scratch/maven-a" --evidence "$scratch/evidence-a"
GPG_BIN="$(command -v gpg)" python3 ci/release-dry-run.py --mode dry-run --targets android \
  --repository "$scratch/maven-b" --evidence "$scratch/evidence-b"
python3 ci/verify-reproducible-publication.py "$scratch/maven-a" "$scratch/maven-b"
```

On Apple silicon with Xcode 26.4.1 and the Android SDK, use `--targets all`
for the full Android + Apple publication. `gnupg`/`gpg` is required; on
Windows the script can locate the gpg shipped in Git for Windows or use
`GPG_BIN`. In a checkout with uncommitted development files, add
`--allow-dirty` to a dry-run only (never staging). The Windows equivalent of
`GPG_BIN` is an environment variable, for example
`$env:GPG_BIN = 'C:\Program Files\Git\usr\bin\gpg.exe'`.

The workflow `.github/workflows/release-dry-run.yml` runs the Ubuntu Android
two-build dry-run automatically on `pull_request` and `main` pushes; the
`macos-26` all-variants job is manual `workflow_dispatch`-only (routine macOS
dry-runs execute on the maintainer's Grok Build cloud virtual Mac). Both jobs
compare payloads, verify signatures and upload `release-dry-run-android` /
`release-dry-run-apple` evidence. Its signatures are temporary dry-run
signatures.

## Maintainer staging rehearsal (real signing key, still no upload)

Prerequisites are a clean committed worktree and an explicitly approved
version. Provide signing material only through the process environment—never
in `gradle.properties`, a command-line Gradle property, shell history, logs or
the repository:

```sh
export ADAPTIVEGLASS_SIGNING_KEY="$(cat /secure/path/adaptiveglass-release-secret.asc)"
read -r -s ADAPTIVEGLASS_SIGNING_PASSWORD && export ADAPTIVEGLASS_SIGNING_PASSWORD
# press Enter after the passphrase was entered silently

python3 ci/release-dry-run.py --mode staging --targets all --version 0.1.0 \
  --repository "$PWD/build/release-staging/maven" \
  --evidence "$PWD/build/release-staging/evidence"
```

The checked-in preview candidate is `0.1.0`. Staging still requires the real
signing key and a clean worktree. The signed `0.1.0` tag and GitHub
prerelease now exist. Maven Central upload remains a separate publishing
step and must use the verified staging bytes.

Use a dedicated, empty staging path for each rehearsal. Verify the resulting
repository and `release-manifest.json.asc` with the public key through your
normal release-review process. The script never uploads; there is no Central
Portal URL option. Gradle also refuses any non-`file` `distributionRepository`
unless a caller explicitly adds `-PallowRemoteDistributionRepository=true`;
that override is intentionally not used by any workflow here.

Actual public release remains a separate manual, maintainer-authorized
process and is blocked by the credentials and decisions in
[release credentials](release-credentials.md). A future upload integration
must keep the dry-run gates, require a protected environment and approved
version/tag, and publish the exact verified bytes—not rebuild a second time
after verification.

## Tagging and release procedure (maintainer gate)

1. Confirm all required automatic CI jobs pass on the exact commit.
2. Confirm credentials, namespace verification, signing key ownership and
   compliance questions in [release credentials](release-credentials.md).
3. Decide version/channel and update `adaptiveglassVersion`, API dumps and
   manifest (if API changed), `THIRD_PARTY_NOTICES.md`, compatibility matrix
   and release notes in a reviewed change. Do not silently bump.
4. Run staging with the real key and verify signatures, manifests and
   reproducible builds on both Android and Apple.
5. Only after explicit maintainer approval, create a signed annotated tag on
   the approved commit and use the authorized Central Portal publishing path.
   Tags, releases and uploads are never created automatically by these
   scripts or workflows.

## Role split and non-goals

- RIN-55 owns release engineering evidence: API/ABI gates, signed local
  publication, SemVer policy, CI wiring, compliance and compatibility docs.
- It does not change AGSL rendering/performance internals (RIN-95), does not
  publish to a public repository, does not enable AdaptiveGlass in MyCHU
  production and does not make a `1.0.0` release.
- iOS physical-device execution is not claimed. Device arm64 publication
  proves archive/KLIB content and compile/link properties, while Simulator CI
  provides runtime evidence.
