# Release credentials, external configuration and maintainer decisions

Status: **signed tag `0.1.0` and GitHub prerelease created; Maven Central
upload is still pending** (2026-12-25).
No secret material has been requested via chat, fabricated, committed or
embedded in CI. Staging used the production key from the process environment
and wrote only a local filesystem repository.

## External ownership and namespace

- [x] **Domain control evidence for `rinn.moe`.** The maintainer confirmed
  Cloudflare DNS control and completed Central Portal TXT verification for
  the `rinn.moe` / `moe.rinn` namespace.
- [x] **Maven Central Portal account and `moe.rinn` namespace.** The
  maintainer confirmed Portal verification of `moe.rinn`. The maintainer
  approved upload of the verified `0.1.0` staging bytes.
- [x] **Maven Central publishing credential format.** The maintainer saved a
  Portal user token outside Git. The token is not in this repository, CI, or
  agent chat. The current repo still has no upload task.

## Signing and release authorization

- [x] **Production OpenPGP signing key.** Dedicated release key fingerprint
  `866280B3A0ECBDD07A00C752FD87FFBB0484B0A2`, UID
  `Rinn (merryxmas) <dev@rinn.moe>`. The public key is published on
  `keyserver.ubuntu.com`. Staging on commit
  `9c84753e4243e7c9fdce303fc821e7c3e57af03b` verified 54/54 signatures with
  this fingerprint. Private key and passphrase remain in the maintainer
  secret store and Cloud Agent runtime secrets only.
- [ ] **GitHub protected environment/branch/tag policy.** Required only if
  upload is automated later. Manual Portal upload does not need a publishing
  workflow in this repository.
- [x] **Release approval record.** The maintainer approved commit
  `9c84753e4243e7c9fdce303fc821e7c3e57af03b`, version `0.1.0`, preview
  channel, confirmed release notes, and public publication. A signed
  annotated tag `0.1.0` and GitHub prerelease were created from that
  commit. Maven Central upload still needs the Portal user token in the
  publishing environment. `1.0.0` and production MyCHU enablement remain
  expressly out of scope.

## Metadata, legal and policy decisions

- [x] **POM identity and contact data.** The maintainer confirmed the public
  developer identity: id `Rinn`, name `Rinn`, email `dev@rinn.moe`, GitHub
  profile `https://github.com/RinnMoe`. Project and SCM URLs remain
  `https://github.com/RinnMoe/AdaptiveGlass`.
- [x] **Copyright attribution/legal review.** The maintainer confirmed the
  root NOTICE copyright line `Copyright 2026 AdaptiveGlass contributors`,
  Apache-2.0 distribution, and retention of the upstream LiquidGlass
  LICENSE/NOTICE in published artifacts and downstream redistributions.
  This record is a maintainer confirmation, not an independent legal opinion.
- [x] **Version/channel and ABI policy sign-off.** The next public candidate
  is the `0.1.0` preview, not `1.0.0`. The checked-in version is `0.1.0`.
  The maintainer confirmed the current SemVer/binary compatibility policy
  and the notes in [release-notes-0.1.0.md](release-notes-0.1.0.md).
  The signed tag and GitHub prerelease now exist. Maven Central upload
  remains a separate publishing step.
- [x] **External consumer confirmation.** The maintainer confirmed that this
  `0.1.0` preview keeps the current compatibility matrix and does not add
  extra Kotlin/AGP/Gradle, OEM, or physical-device qualification claims.
- [x] **Publishing integration choice.** Default prepared path is a
  maintainer-run Central Portal manual bundle upload of the verified staging
  bytes. A separately reviewed Gradle publishing plugin/workflow is not
  selected. The maintainer approved that upload path.

## What this repository can verify

- Public API/ABI baseline and negative drift behavior on the pinned macOS CI
  toolchain; manifest self-tests locally.
- Local filesystem signed publication, signature verification and
  artifact/license/namespace/path audit.
- Byte-for-byte reproducibility of two clean publications.
- Production-key staging evidence for `0.1.0` is in
  [evidence/0.1.0-staging](evidence/0.1.0-staging/README.md).

The remaining release gate is uploading the verified staging bytes through
Central Portal. See [0.1.0 publication prep](0.1.0-publication-prep.md).
