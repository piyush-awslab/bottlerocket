# Direct Rust UEFI bootloader qualification

The goal is a minimal Rust replacement for shim and EFI GRUB that preserves
Secure Boot, `settings.boot` kernel and init parameters, bootconfig, and
Bottlerocket's A/B updates on x86 and ARM.

This experimental feature selects the Rust loader for fresh UEFI images.
The final normal-SDK x86 images passed the checks below. Native ARM
qualification remains incomplete.
This snapshot covers evidence available on December 9, 2026 at 09:15 UTC.
The five pull requests remain drafts, with no claim of passing remote CI
or merge readiness.

See the [native ARM qualification appendix](rust-bootloader-native-arm-qualification.md)
for results recorded after this snapshot.

## Component ownership

The change spans five repositories.

| Repository | Responsibility |
| --- | --- |
| [Bottlerocket](https://github.com/piyush-awslab/bottlerocket/pull/1) | Signing profiles, update-test generation, and qualification documentation. |
| [Core kit](https://github.com/piyush-awslab/bottlerocket-core-kit/pull/7) | Feature-dependent loader selection, direct mdadm shutdown execution, and Rust license packaging. |
| [Kernel kit](https://github.com/piyush-awslab/bottlerocket-kernel-kit/pull/1) | Boot policy, authentication, disk access, EFI adapter, loader RPM, and firmware tests. |
| [SDK](https://github.com/piyush-awslab/bottlerocket-sdk/pull/1) | Both UEFI target libraries and `rust-lld` in the normal Rust toolchain. |
| [Twoliter](https://github.com/piyush-awslab/twoliter/pull/1) | Image-feature validation, signed ESP assembly, PCR prediction, and build-tool fixes. |

Default variants and published dependency pins remain unchanged.
The loader package requires a coordinated release of the companion SDK.

## Compatibility and trust

Firmware authenticates the loader through its existing `db` authority.
The loader embeds the separate vendor certificate and configuration public
key. It verifies the kernel's Authenticode signature and the detached
OpenPGP signature on `grub/grub.cfg` before starting Linux.
The signed configuration continues to protect the dm-verity root digest.
The vendor certificate stays outside firmware `db`, so it cannot authorize
a raw kernel that bypasses the authenticated configuration.

The loader implements Bottlerocket's supported configuration grammar,
GPT slot selection, and retry policy. It has no interactive shell,
network stack, module loader, or general GRUB interpreter.
It checks firmware `dbx` revocations, including when it selects an older slot.

The PRIVATE partition's optional `bootconfig.data` remains an opaque initrd.
The settings API and Twoliter bootconfig crate retain ownership of its
contents. A missing file permits boot without mutable boot parameters.

Ordinary A/B updates preserve the installed EFI system partition, or ESP.
They do not migrate an existing GRUB installation to Rust.
Installed GRUB continues to consume compatible new payloads, and a fresh
Rust installation can consume compatible older payloads.
Loader replacement and trust rotation need a separate ESP deployment
procedure. The x86 BIOS path retains GRUB.

The feature requires Secure Boot and the standard unencrypted image layout.
It rejects UKI, EIF, standalone, and encrypted image combinations.
The Rust ESP contains the signed Rust fallback executable and no shim,
EFI GRUB, or MokManager executable.

The EFI adapter temporarily replaces the Security2 callback for one
authenticated kernel buffer and restores it before `StartImage`.
UEFI does not define callback replacement as an extension interface.
Each firmware platform therefore needs runtime qualification.

## Coverage from GRUB updates

The qualification matrix follows the behaviors exercised in earlier GRUB
changes:

- [Bottlerocket #3097](https://github.com/bottlerocket-os/bottlerocket/pull/3097)
  checks trusted and untrusted loader, kernel, and configuration signatures.
- [Bottlerocket #3775](https://github.com/bottlerocket-os/bottlerocket/pull/3775)
  covers both EFI architectures, BIOS, updates, downgrades, and revocation.
- [Kernel kit #228](https://github.com/bottlerocket-os/bottlerocket-kernel-kit/pull/228)
  covers A/B selection and corrupt-root recovery.
- [Kernel kit #640](https://github.com/bottlerocket-os/bottlerocket-kernel-kit/pull/640)
  covers all three kernel series, old and new loaders, rollback, corruption,
  and signature refusal.
- [Bottlerocket #1701](https://github.com/bottlerocket-os/bottlerocket/pull/1701)
  checks GPT priorities through updates and failed boots.
- [Bottlerocket #1980](https://github.com/bottlerocket-os/bottlerocket/pull/1980)
  checks bootconfig and effective boot parameters.

These historical results define coverage. They are not evidence that the new
loader passes the same tests.


## Current normal-SDK results

Both loader targets use the SDK's normal Rust 1.99.1 compiler, target
libraries, and linker. The separate Rust 1.98 compiler has been removed.
The certificate chain borrows its signer and vendor certificates while
authentication and revocation checks run. The public verified-kernel
interface and policy outcomes remain unchanged.

SDK builds and both UEFI link checks passed on x86 and native ARM hosts.
On each host, loader source checks passed formatting, 46 production tests,
host and both UEFI-target Clippy checks, both release builds, and the
retained dependency-policy check.
Baseline and candidate probes each passed 56 tests and produced identical
results for 17,019 policy inputs.
These checks establish source and compiler behavior, not firmware boot.

Both loader RPMs and full kernel and core kits passed their ordinary
wrappers on the x86 build host. Compiler and linker observations bind the
loader RPM builds to the normal SDK.
Four x86 image builds and their offline inspections passed, covering the
GRUB source image and Rust images for Linux 6.18, 6.1, and 6.12.
These are x86-host builds, including the cross-built ARM kits.

Twoliter's complete `make build` passed on x86 and native ARM with matching
source and lockfile identities. Each run passed formatting, Clippy,
dependency license, bans, and source checks, attribution, release
compilation, 711 release tests, and 20 integration tests. Each release stage
reported 56 ignored tests. Full dependency checks, including advisories,
passed against the same retained advisory snapshot.
Installed CLI and ordinary Pipesys lifecycle checks passed on both hosts.
The x86 CLI also passed real OCI update and fetch controls with runtime
and attestation descriptors in both orders. The native equivalent still
awaits the actual native registry artifacts.

### Final x86 runtime cases

The final `aws-k8s-1.37` cases ran on `m6i.large` in `us-west-2`.
They used private test images for versions 1.70.0 and 1.70.1 with local
Secure Boot signing keys.

| Case | Result | Behavior checked |
| --- | --- | --- |
| `grub-update` | PASS | Installed GRUB boots the new payload, rollback, another upgrade, and downgrade. |
| `rust-update` | PASS | Installed Rust boots the older payload, rollback, another downgrade, and upgrade. |
| `rust-corrupt-root` | PASS | A staged ROOT fault causes automatic recovery to the successful slot, followed by a clean updater retry. |
| `rust-corrupt-boot` | PASS | A staged BOOT fault exhausts retries and recovers to the successful slot, followed by a clean updater retry. |

Each case passed its identity, evidence validation, recorded-judgement
verification, and transition checks.
The four final cases contain 22 distinct boots and 727 observation records.
They preserve Secure Boot, firmware trust, ESP bytes, and persistent
bootconfig. Repeated and quoted kernel values, a flag, and init log level
`notice` remain effective after the configured reboot and update transitions.

The records retain 18 reboot transport ERROR observations.
Each has a delivered reboot command and a subsequent distinct boot ID.
The case and transition checks passed under their original reboot rules.
Those records do not establish complete reboot-command output.

One captured initial Rust boot passed all 18 filesystem checks and
13 runtime checks. The filesystem replay used a separately reviewed
correction to the module-path comparison on the same complete capture.
Its original failed replay remains recorded.
That same boot passed all 14 PCR replays and all 12 available predictions,
with exact loader and kernel measurement identities.
This proves measured boot for the captured initial boot, not every reboot.

Exact cleanup receipts cover the four final instances, their eight EBS
volumes, four network interfaces, and temporary repository grants.
Private publication AMIs and snapshots remain retained separately.

The first normal-SDK `rust-update` attempt remains FAIL because its two
initial collectors returned incomplete output.
A fresh run with separate script and child input completed those collectors
and passed all case checks. The failed attempt has separate cleanup
evidence and does not count toward the four passing cases.

### Local x86 firmware cases

The final QEMU matrix passed 13 cases across 14 boot attempts.
It covers trusted boot, wrong firmware enrollment, changed or unsigned
kernels, changed configuration or signature, missing bootconfig, retry
fallback, BIOS boot, Linux 6.1 and 6.12, no TPM, and vendor-certificate
revocation.
The Linux 6.1 and 6.12 cases use matched OS images.
Three separate offline verity cases each accepted the original ROOT bytes
and rejected an independent one-bit corruption.

Positive TPM boots passed the loader's single-kernel-measurement and
PCR4 replay checks. The QEMU evidence does not independently compare guest
PCRs with all Twoliter predictions.
The initial 2 MiB firmware attempts remain failed TPM checks.
The passing runs use the corrected TPM2-capable 4 MiB firmware with
equivalent enrolled trust.

### Native ARM work still required

The native ARM SDK, loader source checks, complete Twoliter build, and
installed CLI checks have passed. The native kernel qualification sequence
is running. Complete native kernel and core kits, assembled ARM images,
and live qualification of those exact images on M6g, M7g, M8g, and G5g
remain pending.
No x86-host build or earlier ARM boot transfers its result to those artifacts.

## Historical ARM evidence

The earlier Rust 1.98 maintained image completed all four Construct cases
and initial measured-boot checks on M6g, M7g, M8g, and G5g.
Those runs have different compiler and artifact identities.
Their original failed attempts remain failed.
The original live `wrong-db` cases remain UNKNOWN on all four families.
Separate paired inference results do not isolate `db` or directly observe
the negative guest's volatile Secure Boot state.

A later targeted M6g experiment booted the certificate-ownership change
with the complete official upstream Rust 1.99.1 compiler distribution.
It replaced only the EFI executable on an existing disk.
SSM reached Online, SecureBoot was 1, SetupMode was 0, and integrity
lockdown was active.
This supports the source change on that firmware.
It does not qualify a normal-SDK package, full image, or native build.
The exact earlier ARM fault instruction and usable firmware stack
capacity remain unproved.

## Qualification boundaries

All results above use test signing profiles and exact retained artifacts.
They do not qualify public production signing, KMS, or ACM PCA.
The EC2 boot tests do not establish Kubernetes node join, conformance,
or GPU workload support.
VMware and other untested firmware remain unqualified.
The A/B cases do not establish an ESP migration or power-loss recovery.

The [signing profile reference](../sbkeys/README.md) describes loader trust
and extending an existing local profile without replacing its keys.
The [Construct suite](../tools/rust-bootloader-tests/README.md) describes
the update, rollback, corruption, and transition checks.
The companion kernel-kit loader README and Twoliter image-feature document
describe their source checks and supported image configuration.

The [earlier qualification snapshot](https://github.com/piyush-awslab/bottlerocket/blob/59177c1a7c76f333a7b8c48207d9f8af0d4c5aa7/docs/rust-bootloader.md)
retains the historical artifact identities and failure records reviewed
before the final normal-SDK x86 runs and native Twoliter gate completed.
