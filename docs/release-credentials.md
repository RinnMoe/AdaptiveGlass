# Release credentials, external configuration and maintainer decisions

Status: **prerequisites not yet supplied or verified in this repository**.
No secret material has been requested via chat, fabricated, committed or
embedded in CI. RIN-55 validates only the local/staging path with throwaway
test keys. The entries below are owned by the maintainer (or a delegated
release owner) and must be confirmed before any public release.

## External ownership and namespace

- [ ] **Domain control evidence for `rinn.moe`.** Identify who can edit the
  authoritative DNS zone and produce/retain the Central Portal verification
  TXT record (or confirm an already verified parent namespace). The `rinn.moe`
  delegation and a previous public lookup were observed historically; this is
  not proof of current operational control.
- [ ] **Maven Central Portal account and `moe.rinn` namespace.** Confirm the
  account owner and that `moe.rinn` (or `moe.rinn.adaptiveglass`) is verified
  for the intended publisher. Record the Portal namespace/profile, groupId
  status and who may publish. Do not claim the group is reserved until the
  Portal shows it.
- [ ] **Maven Central publishing credential format.** Choose Portal user token
  or approved publishing-plugin credential; store it outside Git, for example
  in a protected GitHub environment or the release owner's secret manager.
  Do not put credentials in `gradle.properties`, workflow files or build logs.
  The current repo intentionally has no upload task, so a separate approved
  publishing integration/command is needed when public release is authorized.

## Signing and release authorization

- [ ] **Production OpenPGP signing key.** Generate or select a dedicated
  release key (not the ephemeral dry-run key), record its public key
  fingerprint and revocation/rotation owner, and keep the armored private key
  plus passphrase in a protected secret store. Export the public key to the
  approved keyserver(s)/release documentation as required by Central. Provide
  only `ADAPTIVEGLASS_SIGNING_KEY` and `ADAPTIVEGLASS_SIGNING_PASSWORD` to the
  staging/upload process environment. Do not reuse personal keys without an
  explicit ownership decision.
- [ ] **GitHub protected environment/branch/tag policy.** If staging/upload is
  automated later, require a GitHub environment with required reviewers,
  restrict secret access and protect release tags. These repository settings
  are external to this checkout and are not configured by RIN-55.
- [ ] **Release approval record.** Explicit maintainer approval of the exact
  commit, version, channel, release notes and public publication. A draft PR
  or passing CI is not approval to tag, merge or publish. `1.0.0` and
  production MyCHU enablement remain expressly out of scope.

## Metadata, legal and policy decisions

- [ ] **POM identity and contact data.** Current POM metadata declares project
  URL `https://github.com/RinnMoe/AdaptiveGlass`, developer id `RinnMoe`,
  name `Rinn`, GitHub profile URL, and SCM URLs from that repository. Confirm
  that these are the desired public identity; decide whether Central requires
  a public developer email/role/organization and supply it through the release
  change. No email address has been invented here.
- [ ] **Copyright attribution/legal review.** Confirm "AdaptiveGlass
  contributors" in the root NOTICE and any organization-specific copyright
  wording. An independent compliance/legal reviewer should confirm Apache-2.0
  obligations, third-party attribution completeness and how the upstream
  LiquidGlass LICENSE/NOTICE must accompany downstream app distributions.
  This task records and audits files; it is not a legal opinion.
- [ ] **Version/channel and ABI policy sign-off.** The maintainer confirmed
  the next public candidate is the `0.1.0` preview, not `1.0.0`. The
  checked-in version may be prepared as `0.1.0` in a reviewed change.
  Tagging and upload still need a separate explicit publication approval.
  Confirm the SemVer/binary compatibility policy in
  [release engineering](release-engineering.md). `1.0.0` requires a separate
  stable-readiness review and explicit maintainer decision.
- [ ] **External consumer confirmation.** Decide which additional consumer
  toolchain/OS combinations (for example Kotlin patch releases, AGP 9.3.2+,
  Gradle 9.8.x, physical iOS devices, additional Android OEM GPUs) need
  qualification before claiming broader compatibility than the matrix.
- [ ] **Publishing integration choice.** Choose whether actual upload will be
  a maintainer-run Central Portal manual bundle upload or a separately
  reviewed Gradle publishing plugin/workflow. That integration must be
  supplied credentials through protected secrets, preserve the verified
  local-staging artifacts, and never run on untrusted pull requests or as an
  implicit branch/tag push in this task.

## What RIN-55 can verify without those inputs

- Public API/ABI baseline and negative drift behavior on the pinned macOS CI
  toolchain; manifest self-tests locally.
- Local filesystem signed publication with a temporary throwaway key,
  signature verification and artifact/license/namespace/path audit.
- Byte-for-byte reproducibility of two clean publications (Android locally
  and in the release dry-run workflow; Apple in the macOS dry-run job).
- No remote upload, no real key use and no public release or tag.

The absence of these external inputs is not a CI failure; it is an explicit
release gate. Maintainer completion of this checklist is required before any
future public release action.
