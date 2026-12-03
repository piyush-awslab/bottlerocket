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

The following results were recorded on December 3, 2026. The loader source is
kernel-kit commit `6b245f241c857fb29c8fbd98fed382d31185498c`. The working ARM
loader uses the complete official Rust 1.98.0 compiler distribution, including
its matching LLVM and UEFI standard library. Its RPM and image were built
through the normal package and Twoliter image paths.

| Check | x86_64 | AArch64 with Rust 1.98.0 |
| --- | --- | --- |
| Actual package inventory, loader code, trust, signatures, and update archives | Pass | Pass |
| Local Secure Boot with and without TPM | Pass | Pass |
| Local signed Linux 6.1, 6.12, and 6.18 handoff | Pass | Pass |
| Local wrong firmware key and modified kernel/configuration refusal | Pass | Pass |
| Local absent bootconfig, retry exhaustion, and vendor dbx revocation | Pass | Pass |
| Complete offline dm-verity tree and one-bit corruption refusal | Pass | Pass |
| Packaged Rust EC2 userspace and effective boot settings | Pass | Pass on four families |
| Rust live PCR replay and Twoliter predictions | Pass | Pass on four families |
| Rust update, downgrade, rollback, and automatic corruption recovery | Pass | Pass on four families |

The four x86 Construct lanes passed their assertions across 725 recorded
checks and 22 observed boots. The same four lanes passed on each ARM family,
covering 2,900 recorded checks and 88 boots. The ARM runs contain 2,196 passing
assertions, 632 information reads, and 72 reboot commands whose transports
ended during reboot. Subsequent boot identities and transition checks verify
those reboots. Every selected run passed evidence validation, independent
judgment, and the transition verifier.

The ARM families were `m6g`, `g5g`, `m7g`, and `m8g`. Tests used `m6g.large`,
`m7g.medium`, and `m8g.medium`. G5g used successful `g5g.xlarge` runs across two
availability zones and `g5g.2xlarge` for BOOT corruption recovery. Earlier
capacity failures remain recorded as UNKNOWN. Some attempt wrappers also
reported resource-inventory errors. A separate final provider check confirmed
all 16 selected instances terminated and all 32 exact EBS volumes and 16
network interfaces were absent.

These lanes cover installed GRUB consuming the new payload, Rust booting both
releases, rollback, automatic ROOT and BOOT fault recovery, and a clean
updater retry after each fault. Every transition preserved Secure Boot,
firmware trust, installed ESP bytes, and bootconfig. Repeated and quoted
kernel values, a flag, and the requested init log level remained effective.
On the captured initial Rust boot of each ARM family, all 14 PCR replays and
all 12 Twoliter predictions matched the live TPM. This measurement result
covers that captured boot, not full event-log replay after every transition.
The x86 initial boot passed the same measurement checks.

The qualified OS disk SHA256 values are:

- x86_64: `4304943080d7d745e8ee14900d8f4cd9a4466169f42f87d58315718fce630955`
- AArch64 with Rust 1.98.0: `9807709663524402bb616e6cd7f21d2d8e5f05f73ed0537ef5572532956f0b90`

The original ARM image built with Rust 1.99 stopped after
`BRBOOT SecureBoot=1` on all four families. Matched SDK and official Rust 1.99
controls also failed to reach userspace during their bounded observations.
The unchanged loader source boots with Rust 1.98.0. This establishes a
compiler-dependent compatibility problem; its precise mechanism remains
unproven. The earlier failed attempts remain separate from the passing runs.

The maintained SDK change installs the complete Rust 1.98.0 distribution
under `/usr/libexec/rust-uefi`. Only the ARM loader package selects it. Normal
SDK builds, UEFI checks, ARM and x86 loader RPMs, and an unchanged ARM
`static-pods` package have passed on an x86 build host. Observed compiler and
linker executions confirm the selection. Default compiler payloads match the
baseline. Newly built loader files differ from the qualified files in eight
CodeView identifier bytes, so they retain distinct artifact identities.
Native ARM SDK/package checks and the full maintained-kit image qualification
are still in progress. The table above applies to the qualified images named
here and does not inherit results for the final maintained image.

The remaining live firmware matrix is also in progress. Original no-TPM
captures booted but failed while collecting evidence with an unavailable host
command; those attempts remain UNKNOWN. The corrected capture uses available
sysfs and device listings and passed independent review against retained live
data and adverse inputs. Local firmware tests remain distinct from live
firmware qualification.

Account-managed SSM automation installed Chronicle in control containers.
The retained installer has no explicit host bootloader, trust, settings,
updater, or reboot operation, and subsequent host assertions match. The
downloaded RPM and historical default SSM document version are unbound, so
the control-container environment is not fully pinned. Those external
commands are excluded from the Construct check counts.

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
