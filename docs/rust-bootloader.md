# Direct Rust UEFI bootloader qualification

The experimental Rust bootloader starts directly from UEFI firmware and boots
the authenticated Linux kernel. It preserves Bottlerocket's boot settings and
standard A/B update format.

This work spans the following draft pull requests:

- [Bottlerocket signing and qualification tools](https://github.com/piyush-awslab/bottlerocket/pull/1)
- [Core kit package selection](https://github.com/piyush-awslab/bottlerocket-core-kit/pull/7)
- [Kernel kit Rust loader](https://github.com/piyush-awslab/bottlerocket-kernel-kit/pull/1)
- [SDK UEFI targets](https://github.com/piyush-awslab/bottlerocket-sdk/pull/1)
- [Twoliter image assembly](https://github.com/piyush-awslab/twoliter/pull/1)

## Compatibility contract

Firmware verifies the loader with its existing `db` authority. The loader
embeds the separate vendor certificate and configuration public key. It
authenticates the signed kernel and `grub.cfg` before starting Linux.
The signed configuration still protects the dm-verity root digest.
The vendor certificate must remain outside firmware `db`.

The PRIVATE partition's `bootconfig.data` remains an opaque initrd. The
settings API and Twoliter bootconfig crate retain ownership of its contents.
The qualification tests set repeated and quoted kernel values, a flag, and
an init parameter through the API. They inspect `/proc/bootconfig`,
`/proc/cmdline`, and the effective init log level after reboot and updates.

Ordinary updates preserve the installed ESP. Updating a GRUB installation
therefore keeps GRUB, which must boot the new payload. A fresh Rust
installation must also boot compatible older payloads. Neither the feature
nor these tests provide an ESP migration or loader trust rotation procedure.
The x86 BIOS path retains GRUB.

The feature requires Secure Boot and the standard unencrypted image layout.
It rejects UKI, EIF, standalone, and encrypted image combinations.
Default variants and published dependency pins remain unchanged.

## Historical coverage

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

## Current results

The following results were recorded on December 3, 2026. The tested loader
source is kernel-kit commit `6b245f241c857fb29c8fbd98fed382d31185498c`.
Both loader RPMs were built with the complete modified SDK, and both images
were assembled through Twoliter's normal image build.

| Check | x86_64 | AArch64 |
| --- | --- | --- |
| Actual package inventory, loader code, trust, signatures, and update archives | Pass | Pass |
| Local Secure Boot with and without TPM | Pass | Pass |
| Signed Linux 6.1, 6.12, and 6.18 handoff | Pass | Pass |
| Wrong firmware key and modified kernel/configuration refusal | Pass | Pass |
| Complete offline dm-verity tree and one-bit corruption refusal | Pass | Pass |
| EC2 userspace and effective boot settings | Pass | Fails before kernel handoff |
| Live PCR replay and Twoliter predictions | Pass | Incomplete |
| Update, downgrade, rollback, and automatic corruption recovery | Pass | Not qualified |

The four x86 Construct lanes passed 725 checks across 22 observed boots.
They cover an existing GRUB installation consuming the new payload, a Rust
installation booting both releases, rollback, automatic ROOT and BOOT fault
recovery, and a clean updater retry after each fault. Every transition
preserved Secure Boot, firmware trust, installed ESP bytes, and bootconfig.
The requested nondefault init log level was effective on all 18 boots after
configuration. On the first packaged EC2 boot, all 14 captured live PCRs
matched event-log replay, and all 12 Twoliter predictions matched the TPM.
The x86 local controls also passed legacy BIOS boot, retry exhaustion, and
vendor-certificate revocation through firmware dbx.

The tested OS disk SHA256 values are:

- x86_64: `4304943080d7d745e8ee14900d8f4cd9a4466169f42f87d58315718fce630955`
- AArch64: `14b695b25ccd8bbded7946691027786601a127b9146db7c59c0a6c0d13b06f4f`

The exact AArch64 image starts with Secure Boot enabled on Graviton, then
stops during CMS SignedData decoding. Diagnostic reads match the successful
local run through the first certificate's TBSCertificate header. The input
bytes match, but the cause and production fix remain unproven. Local ARM
success does not establish cloud boot, settings, TPM, or update compatibility.

## Reproduce the checks

Build the SDK with both UEFI targets and run its `make test-uefi` check.
Build `br-bootloader` for both architectures through the kernel kit package
build. Assemble images with the changed core kit package selection and
Twoliter's `rust-bootloader = true` feature.

Use the same vendor, configuration, and TUF trust for the source and target
releases. An existing local profile can add the loader identity without
rotating its keys:

```sh
sbkeys/generate-local-sbkeys \
  --sdk-image "$SDK_IMAGE" \
  --output-dir "$SIGNING_PROFILE" \
  --add-bootloader-key
```

Inspect the assembled image's own application inventory, ESP files, embedded
public trust, and kernel/configuration signatures. The ESP must contain only
the Rust firmware fallback executable. The x86 package inventory still
contains GRUB for BIOS support.

The kernel kit's `tools/test-rust-bootloader` runs the x86 QEMU boot and refusal
matrix on disposable copies. Its README documents the firmware and variable
store inputs. The matrix includes wrong firmware keys, modified and unsigned
kernels, modified configuration and signatures, absent bootconfig, exhausted
retries, and BIOS boot.

The [Construct suite](../tools/rust-bootloader-tests/README.md) runs real
updates, downgrades, rollback, corruption recovery, and clean retries. It
requires source and target images plus a signed repository containing both
releases. Its verifier binds the evidence to the exact test definition and
recorded run, then checks slot selection, boot identity, unchanged ESP,
firmware trust, and persistent bootconfig.

The corruption tests hash the staged BOOT, ROOT, and HASH partitions against
the actual target archives before modifying one bit. The ROOT test must
recover automatically through dm-verity's `restart_on_corruption`; an
external reboot does not satisfy that test.

## Qualification limits

The firmware handoff temporarily replaces the Security2 callback for one
authenticated kernel buffer. UEFI does not define callback replacement as
an extension interface. Each firmware platform therefore needs runtime
qualification.

VMware and other untested firmware are not qualified by QEMU or EC2 results.
Booting another kernel series with a common root image tests the loader's
kernel handoff; it does not test that variant's full workload or modules.
An unconfigured Kubernetes image does not establish node join or conformance.
Source tests, hand-assembled probe images, and earlier AMIs do not replace
tests of the final SDK-built package and assembled image.
