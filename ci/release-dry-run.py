#!/usr/bin/env python3
"""Create a signed, audited Maven publication in a local staging directory.

The script intentionally has no upload, Central Portal, or remote repository
support. In dry-run mode it creates a throwaway signing key inside a temporary
GnuPG home; that key is deleted on exit and must never be treated as a release
key. Staging mode uses ADAPTIVEGLASS_SIGNING_KEY and
ADAPTIVEGLASS_SIGNING_PASSWORD from the process environment and still writes
only to the caller's local directory.

Examples:
  python ci/release-dry-run.py --targets android --repository ../staging/maven \
      --evidence ../staging/evidence
  ADAPTIVEGLASS_SIGNING_KEY="$(cat ~/.secrets/adaptiveglass-release.asc)" \
  ADAPTIVEGLASS_SIGNING_PASSWORD="..." \
    python ci/release-dry-run.py --mode staging --targets all \
      --version 0.1.0-rc.1 --repository ../staging/maven \
      --evidence ../staging/evidence
"""
import argparse
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from release_policy import parse_semver  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
PAYLOAD_SUFFIXES = {".jar", ".aar", ".klib", ".zip", ".pom", ".module", ".json"}
CHECKSUM_SUFFIXES = (".md5", ".sha1", ".sha256", ".sha512")


def sha256_bytes(content):
    return hashlib.sha256(content).hexdigest()


def sha256_file(path):
    return sha256_bytes(path.read_bytes())


def checked_in_version(root):
    text = (root / "gradle.properties").read_text(encoding="utf-8")
    match = re.search(r"^adaptiveglassVersion=(.+)$", text, re.MULTILINE)
    if not match:
        raise RuntimeError("gradle.properties has no adaptiveglassVersion")
    return match.group(1).strip()


def git_state(root):
    try:
        commit = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=root, text=True
        ).strip()
        status = subprocess.check_output(
            ["git", "status", "--porcelain"], cwd=root, text=True
        ).strip()
    except (OSError, subprocess.CalledProcessError) as error:
        raise RuntimeError("release dry-run requires a Git checkout") from error
    return commit, status


def find_gpg():
    candidates = []
    if os.environ.get("GPG_BIN"):
        candidates.append(os.environ["GPG_BIN"])
    candidates.append(shutil.which("gpg"))
    if os.name == "nt":
        for base in (os.environ.get("ProgramFiles"), os.environ.get("ProgramFiles(x86)")):
            if base:
                candidates.append(str(Path(base) / "Git/usr/bin/gpg.exe"))
                candidates.append(str(Path(base) / "GnuPG/bin/gpg.exe"))
    for candidate in candidates:
        if candidate and Path(candidate).is_file():
            return str(Path(candidate))
    raise RuntimeError("GnuPG 'gpg' was not found; install gnupg or set GPG_BIN")


def gnupg_environment(gpg, home):
    env = os.environ.copy()
    home = Path(home).resolve()
    if os.name == "nt" and "git" in gpg.lower():
        # Git for Windows ships an MSYS2 gpg that expects /c/... paths.
        drive = home.drive[0].lower()
        rest = home.as_posix().split(":/", 1)[1]
        env["GNUPGHOME"] = f"/{drive}/{rest}"
    else:
        env["GNUPGHOME"] = str(home)
    return env


def run_gpg(gpg, env, args, *, label, input_text=None):
    result = subprocess.run(
        [gpg, "--batch", "--no-tty", *args],
        env=env,
        capture_output=True,
        text=True,
        input=input_text,
    )
    if result.returncode != 0:
        raise RuntimeError(f"{label} failed:\n{result.stderr.strip()}")
    return result


def kill_gpg_agent(gpg, env):
    conf = shutil.which("gpgconf")
    if not conf:
        sibling = Path(gpg).with_name("gpgconf.exe" if os.name == "nt" else "gpgconf")
        if sibling.is_file():
            conf = str(sibling)
    if conf:
        subprocess.run([conf, "--kill", "gpg-agent"], env=env, capture_output=True)


def list_primary_fingerprints(gpg, env):
    result = run_gpg(gpg, env, ["--with-colons", "--list-secret-keys"], label="list secret keys")
    fingerprints = []
    for line in result.stdout.splitlines():
        fields = line.split(":")
        if fields and fields[0] == "fpr":
            fingerprints.append(fields[9])
    if not fingerprints:
        raise RuntimeError("no imported signing key fingerprint was found")
    return fingerprints


def prepare_signing(mode, gpg, temp_dir):
    if mode == "dry-run":
        # Keep the GnuPG socket path short enough for the macOS sockaddr limit.
        home = temp_dir / "s"
        home.mkdir(mode=0o700)
        env = gnupg_environment(gpg, home)
        # Throwaway dry-run key: no passphrase and deleted with the temporary
        # GnuPG home. This also avoids GnuPG 2.4-specific private-key protection
        # encodings that some Bouncy Castle versions cannot parse.
        password = ""
        uid = "AdaptiveGlass Dry Run (NOT A RELEASE KEY) <adaptiveglass-dry-run@invalid.example>"
        run_gpg(
            gpg,
            env,
            [
                "--pinentry-mode",
                "loopback",
                "--passphrase",
                "",
                "--quick-generate-key",
                uid,
                "ed25519",
                "sign",
                "1d",
            ],
            label="ephemeral signing key generation",
        )
        fingerprints = list_primary_fingerprints(gpg, env)
        primary = fingerprints[0]
        secret_path = temp_dir / "ephemeral-secret.asc"
        run_gpg(
            gpg,
            env,
            [
                "--armor",
                "--output",
                str(secret_path),
                "--export-secret-keys",
                primary,
            ],
            label="ephemeral secret key export",
        )
        # Keep the armored block's bytes (including CRLF produced on Windows):
        # Gradle's Bouncy Castle parser rejects a checksum after newline
        # translation by pathlib's default text mode.
        key = secret_path.read_bytes().decode("ascii")
        origin = "ephemeral-dry-run-not-for-release"
    else:
        key = os.environ.get("ADAPTIVEGLASS_SIGNING_KEY")
        password = os.environ.get("ADAPTIVEGLASS_SIGNING_PASSWORD", "")
        if not key or not key.strip():
            raise RuntimeError(
                "staging mode requires ADAPTIVEGLASS_SIGNING_KEY in the environment"
            )
        home = temp_dir / "s"
        home.mkdir(mode=0o700)
        env = gnupg_environment(gpg, home)
        secret_path = temp_dir / "maintainer-public-input.asc"
        secret_path.write_text(key, encoding="utf-8")
        if os.name != "nt":
            secret_path.chmod(stat.S_IRUSR | stat.S_IWUSR)
        run_gpg(gpg, env, ["--import", str(secret_path)], label="maintainer key import")
        fingerprints = list_primary_fingerprints(gpg, env)
        primary = fingerprints[0]
        origin = "maintainer-environment"

    public_path = temp_dir / "signing-public-key.asc"
    run_gpg(
        gpg,
        env,
        ["--armor", "--output", str(public_path), "--export", primary],
        label="public key export",
    )
    if "PRIVATE KEY" in public_path.read_text(encoding="ascii"):
        raise RuntimeError("public export unexpectedly contains private key material")
    return {
        "home": home,
        "env": env,
        "key": key,
        "password": password,
        "primary": primary,
        "public_path": public_path,
        "origin": origin,
    }


def ensure_empty_directory(path, label):
    path = path.resolve()
    if path.exists() and (not path.is_dir() or any(path.iterdir())):
        raise RuntimeError(f"{label} must be absent or an empty directory: {path}")
    path.mkdir(parents=True, exist_ok=True)
    return path


def gradle_executable(root):
    name = "gradlew.bat" if os.name == "nt" else "gradlew"
    path = root / name
    if not path.is_file():
        raise RuntimeError(f"missing Gradle wrapper: {path}")
    return str(path)


def publish(root, repository, version, targets):
    command = [gradle_executable(root), "clean"]
    if targets == "all":
        command += [
            ":adaptiveglass-core:publishAllPublicationsToDistributionRepository",
            ":adaptiveglass-material3:publishAllPublicationsToDistributionRepository",
        ]
    else:
        command += [
            ":adaptiveglass-core:publishKotlinMultiplatformPublicationToDistributionRepository",
            ":adaptiveglass-core:publishAndroidPublicationToDistributionRepository",
            ":adaptiveglass-material3:publishKotlinMultiplatformPublicationToDistributionRepository",
            ":adaptiveglass-material3:publishAndroidPublicationToDistributionRepository",
        ]
    command += [
        f"-PadaptiveglassVersion={version}",
        "-PreleaseSigningRequired=true",
        f"-PdistributionRepository={repository}",
        "--console=plain",
        "--no-build-cache",
    ]
    return command


def run_logged(command, cwd, env, log_path):
    with log_path.open("w", encoding="utf-8", newline="\n") as log:
        log.write("COMMAND: " + " ".join(command) + "\n")
        log.flush()
        process = subprocess.Popen(
            command,
            cwd=cwd,
            env=env,
            stdout=log,
            stderr=subprocess.STDOUT,
        )
        return process.wait()


def is_payload(path):
    name = path.name
    if name.startswith("maven-metadata"):
        return False
    if name.endswith(CHECKSUM_SUFFIXES) or name.endswith(".asc"):
        return False
    return path.suffix in PAYLOAD_SUFFIXES


def create_verifier_keyring(gpg, temp_dir, public_path):
    home = temp_dir / "v"
    home.mkdir(mode=0o700)
    env = gnupg_environment(gpg, home)
    run_gpg(gpg, env, ["--import", str(public_path)], label="verification public key import")
    return env


def verify_artifacts(gpg, verify_env, repository):
    payloads = sorted(path for path in repository.rglob("*") if path.is_file() and is_payload(path))
    signatures = sorted(path for path in repository.rglob("*.asc") if path.is_file())
    signature_targets = {path.with_name(path.name[:-4]) for path in signatures}
    if not payloads:
        raise RuntimeError("no published payload artifacts were found")
    missing = [str(path.relative_to(repository)) for path in payloads if path not in signature_targets]
    unexpected = [
        str(path.relative_to(repository))
        for path in signatures
        if not is_payload(path.with_name(path.name[:-4]))
    ]
    if missing:
        raise RuntimeError(f"published payloads without detached signatures: {missing}")
    if unexpected:
        raise RuntimeError(f"unexpected or orphaned signatures: {unexpected}")

    records = []
    for signature in signatures:
        target = signature.with_name(signature.name[:-4])
        fingerprint = verify_detached(gpg, verify_env, signature, target)
        records.append(
            {
                "path": target.relative_to(repository).as_posix(),
                "sha256": sha256_file(target),
                "size": target.stat().st_size,
                "signature": {
                    "path": signature.relative_to(repository).as_posix(),
                    "sha256": sha256_file(signature),
                    "size": signature.stat().st_size,
                },
                "signerFingerprint": fingerprint,
            }
        )
    return records


def verify_detached(gpg, verify_env, signature, target):
    result = subprocess.run(
        [
            gpg,
            "--batch",
            "--no-tty",
            "--status-fd=1",
            "--verify",
            str(signature),
            str(target),
        ],
        env=verify_env,
        capture_output=True,
        text=True,
    )
    status = result.stdout
    if (
        result.returncode != 0
        or "[GNUPG:] VALIDSIG " not in status
        or "[GNUPG:] GOODSIG " not in status
    ):
        raise RuntimeError(
            f"signature verification failed for {target.name}: {result.stderr.strip()}"
        )
    return next(
        line.split()[2]
        for line in status.splitlines()
        if line.startswith("[GNUPG:] VALIDSIG ")
    )


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--mode", choices=("dry-run", "staging"), default="dry-run")
    parser.add_argument("--version")
    parser.add_argument("--targets", choices=("auto", "android", "all"), default="auto")
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--allow-dirty", action="store_true")
    args = parser.parse_args(argv)

    try:
        if args.mode == "dry-run":
            version_text = args.version or checked_in_version(ROOT)
            if args.targets == "auto":
                targets = "all" if sys.platform == "darwin" else "android"
            else:
                targets = args.targets
        else:
            if not args.version:
                raise RuntimeError("staging mode requires an explicit --version")
            if args.allow_dirty:
                raise RuntimeError("--allow-dirty is not permitted in staging mode")
            version_text = args.version
            targets = "all" if args.targets == "auto" and sys.platform == "darwin" else args.targets
            if targets == "auto":
                targets = "android"
        version = str(parse_semver(version_text))
        commit, status = git_state(ROOT)
        if status and not args.allow_dirty:
            raise RuntimeError("worktree is dirty; commit first or use --allow-dirty only for dry-run")
        if args.mode == "staging" and status:
            raise RuntimeError("staging mode requires a clean worktree")

        repository = ensure_empty_directory(args.repository, "repository")
        evidence = ensure_empty_directory(args.evidence, "evidence")
        gpg = find_gpg()
        with tempfile.TemporaryDirectory(prefix="agrel-") as temp:
            temp_dir = Path(temp)
            signing = prepare_signing(args.mode, gpg, temp_dir)
            verify_env = create_verifier_keyring(gpg, temp_dir, signing["public_path"])
            command = publish(ROOT, repository, version, targets)
            env = os.environ.copy()
            env["ADAPTIVEGLASS_SIGNING_KEY"] = signing["key"]
            env["ADAPTIVEGLASS_SIGNING_PASSWORD"] = signing["password"]
            env.pop("ORG_GRADLE_PROJECT_distributionRepository", None)
            log_path = evidence / "publish.log"
            return_code = run_logged(command, ROOT, env, log_path)
            if return_code != 0:
                tail = "\n".join(log_path.read_text(encoding="utf-8", errors="replace").splitlines()[-80:])
                raise RuntimeError(f"Gradle publication failed with exit {return_code}:\n{tail}")

            audit_target = "apple" if targets == "all" else "android"
            audit = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "ci/audit-publication.py"),
                    str(repository),
                    str(ROOT),
                    audit_target,
                    version,
                ],
                cwd=ROOT,
                capture_output=True,
                text=True,
            )
            (evidence / "audit.log").write_text(
                audit.stdout + audit.stderr, encoding="utf-8", newline="\n"
            )
            if audit.returncode != 0:
                raise RuntimeError(
                    f"publication audit failed:\n{(audit.stdout + audit.stderr).strip()}"
                )

            records = verify_artifacts(gpg, verify_env, repository)
            public_bytes = signing["public_path"].read_bytes()
            (evidence / "signing-public-key.asc").write_bytes(public_bytes)
            manifest = {
                "schema": "adaptiveglass-signed-local-publication-v1",
                "mode": args.mode,
                "releaseCandidateForProduction": False,
                "version": version,
                "commit": commit,
                "targets": targets,
                "generatedAt": dt.datetime.now(dt.timezone.utc).isoformat(),
                "worktreeClean": not status,
                "signing": {
                    "origin": signing["origin"],
                    "dryRunEphemeralKey": args.mode == "dry-run",
                    "primaryFingerprint": signing["primary"],
                    "publicKeySha256": sha256_bytes(public_bytes),
                    "privateKeyStoredInEvidence": False,
                },
                "artifacts": records,
                "counts": {
                    "payloads": len(records),
                    "verifiedDetachedSignatures": len(records),
                },
            }
            (evidence / "release-manifest.json").write_text(
                json.dumps(manifest, indent=2, sort_keys=True) + "\n",
                encoding="utf-8",
                newline="\n",
            )
            manifest_asc = evidence / "release-manifest.json.asc"
            sign_args = []
            sign_input = None
            if signing["password"]:
                sign_args = ["--pinentry-mode", "loopback", "--passphrase-fd", "0"]
                sign_input = signing["password"] + "\n"
            run_gpg(
                gpg,
                signing["env"],
                [
                    *sign_args,
                    "--armor",
                    "--detach-sign",
                    "--output",
                    str(manifest_asc),
                    str(evidence / "release-manifest.json"),
                ],
                label="manifest signature",
                input_text=sign_input,
            )
            verify_detached(
                gpg, verify_env, manifest_asc, evidence / "release-manifest.json"
            )
            kill_gpg_agent(gpg, signing["env"])
            kill_gpg_agent(gpg, verify_env)

        print(
            f"PASS signed local publication {args.mode}: version={version} targets={targets} "
            f"payloads={len(records)} verifiedSignatures={len(records)} "
            f"keyOrigin={args.mode == 'dry-run' and 'ephemeral-not-for-release' or 'maintainer-env'} "
            "manifestSignature=verified upload=none"
        )
    except (AssertionError, OSError, RuntimeError, ValueError) as error:
        print(f"FAIL signed local publication: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
