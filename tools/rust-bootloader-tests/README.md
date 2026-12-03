# Rust loader A/B update tests

This suite generates Construct definitions that test compatibility between an
existing GRUB installation, a new Rust loader installation, and both releases'
signed update payloads. It uses Construct's normal AMI, repository descriptor,
region, network and instance-profile arguments.

The existing GRUB AMI must run `SOURCE_VERSION`. The packaged Rust AMI must run
`TARGET_VERSION`. The update repository must contain both releases, signed by
the TUF root trusted by both images. Ordinary updates preserve the installed
ESP; these tests do not migrate an existing GRUB installation to Rust.

The suite targets x86_64 and aarch64 EC2 UEFI instances with NitroTPM. It
requires Python 3.11 or newer, `lz4`, a built Construct checkout, AWS credentials
in the usual provider chain, and the permissions required by Construct. Do not
put credentials or signing keys in this directory.

## Prepare the definitions

Set the source and target versions, variant, architecture, final target archive
directory, and Construct checkout. Use `x86_64` or `aarch64` for `ARCH`, matching
both AMIs and their update payloads. The archive directory must contain exactly
one real BOOT, ROOT and HASH `.lz4` file.

```sh
./payload-manifest.py "$TARGET_ARCHIVES" target-payload.json
./generate-tests.py \
  --construct-repo "$CONSTRUCT_REPO" \
  --output prepared \
  --source-version "$SOURCE_VERSION" \
  --target-version "$TARGET_VERSION" \
  --variant "$VARIANT" \
  --arch "$ARCH" \
  --payload-manifest target-payload.json
brtest list --repo prepared/test-repo --format json
```

The generator copies Construct's current allowlist and its documentation into
the prepared fixture repository. `prepared/matrix.json` records the expected
version, slot and transition for each boot. If you omit `--arch`, the generator
uses `x86_64`. The default instance type is `m6i.large` for `x86_64` and
`m6g.large` for `aarch64`.

## Run the matrix

Provide a fresh run prefix, the GRUB source AMI, the packaged Rust target AMI,
and a Construct update-repository descriptor. Set `INSTANCE_TYPE` to an instance
type that supports your architecture and NitroTPM. Use the default above or
select another family with `--instance-type`. Supply the usual infrastructure
arguments for your account:

```sh
common=(
  --repo prepared/test-repo
  --update-repo "$UPDATE_REPO"
  --region "$REGION"
  --instance-profile "$INSTANCE_PROFILE"
  --instance-type "$INSTANCE_TYPE"
  --subnet "$SUBNET"
  --security-group "$SECURITY_GROUP"
  --runs-dir runs
)
brtest run grub-update --ami "$SOURCE_AMI" \
  --run-id "$RUN_PREFIX-grub" "${common[@]}"
brtest run rust-update --ami "$TARGET_AMI" \
  --run-id "$RUN_PREFIX-rust" "${common[@]}"
brtest run rust-corrupt-root --ami "$TARGET_AMI" \
  --run-id "$RUN_PREFIX-root" "${common[@]}"
brtest run rust-corrupt-boot --ami "$TARGET_AMI" \
  --run-id "$RUN_PREFIX-boot" "${common[@]}"
```

Use disposable AMI launches. The corruption tests intentionally modify a
staged partition. Construct owns instance termination and removes its
temporary repository grant.

| Test | Expected transitions after settings configuration |
| --- | --- |
| `grub-update` | Source A → target B → rollback source A → target B → downgrade source A |
| `rust-update` | Target A → downgrade source B → rollback target A → source B → target A |
| `rust-corrupt-root` | Target A → source B → stage and corrupt target A → recover source B → retry target A |
| `rust-corrupt-boot` | Same sequence, with a fault in the staged BOOT partition |

Each corruption test first proves that the staged BOOT, ROOT and HASH bytes
match the final target archives. The payload manifest derives a one-bit fault
from the actual filesystem magic: EROFS uses offset 1024 and changes `e2` to
`62`; ext4 uses offset 1080 and changes `53` to `52`. The test asserts the
complete magic before and after the write, records the changed partition
digest, and records the unchanged HASH digest. The ROOT case exercises dm-verity's
`restart_on_corruption`; the BOOT case exercises loader failure and firmware
reset. Both require exhausted retry state, recovery to the old successful
slot, and a successful clean updater retry.

## Verify the evidence

Run these checks for every completed run:

```sh
brtest validate --repo prepared/test-repo "$RUN_DIRECTORY/evidence.json"
brtest judge --repo prepared/test-repo --verify "$RUN_DIRECTORY/evidence.json"
./verify-transitions.py "$RUN_DIRECTORY" --suite-dir prepared
```

The verifier requires a Construct PASS, different observed boot IDs, expected
versions and GPT slots, successful real updater commands, correct partition
UUIDs, unchanged ESP bytes, unchanged firmware trust and unchanged persistent
bootconfig bytes. It writes `transition-invariants.json` beside the original
evidence. A reboot command can lose its transport during shutdown; the new
kernel boot ID is the independent reboot evidence.

The extra `grub-parameters` and `rust-parameters` definitions provide a
two-boot parameter preflight. `grub-parameters` expects the source version, and
`rust-parameters` expects the target version. They use the normal `--ami`
argument and do not require `--update-repo`.
