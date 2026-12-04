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

Ordinary A/B updates preserve the installed ESP. They do not migrate a GRUB
installation to Rust. GRUB remains installed and boots the new payload.
A fresh Rust installation must also boot compatible older payloads.
Neither the feature nor these tests provide an ESP migration or loader
trust rotation procedure.
The x86 BIOS path retains GRUB.

The feature requires Secure Boot and the standard unencrypted image layout.
It rejects UKI, EIF, standalone, and encrypted image combinations.
Default variants and published dependency pins remain unchanged.
Merging the ARM loader package requires a coordinated SDK release.
These private Rust 1.98 tests do not establish SDK release readiness.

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

Comparison with the executed x86 tests found that the maintained ARM plan
covers every architecture-applicable behavior. It retains the four Construct
cases, their original predicates and transition verifier, and all 12 firmware
case definitions. No additional runtime case is required by that comparison.
The planned cases still need their own passing results.

## Qualification status

This draft records results available on December 4, 2026 at 13:26 UTC.
Full ARM qualification is incomplete. The maintained image has completed
all four Construct cases and initial measured-boot checks on M6g, M7g,
M8g, and G5g. The G5g D6 matrix passed. D3 and D5 remain FAIL.
Live no-TPM, all four kernel and configuration authentication refusal cases,
missing bootconfig, retry fallback, and vendor-certificate revocation passed
on M6g, M7g, and M8g. Their matched Linux 6.1 continuation checks also
passed after filesystem collection resumed on the retained instances.
Fresh matched Linux 6.12 cases passed all console, host, and filesystem
checks on all three western families. The earlier mixed Linux 6.12 attempt
and the original diagnostic failure remain recorded separately.
All eleven western live firmware cases have settled outcomes, including
the original wrong-enrollment UNKNOWN verdicts and separate paired inference.
All eleven eastern live firmware cases remain incomplete at this cutoff.

The retained remote inspection at 12:28 UTC confirmed that all five pull
requests were open drafts. It does not establish passing CI.

### Maintained compiler and image

The SDK installs the complete official Rust 1.98.0 compiler distribution
with its matching LLVM and AArch64 UEFI standard library under
`/usr/libexec/rust-uefi`.
The loader package selects that compiler only when `_cross_arch` is
`aarch64`. The x86 loader and ordinary packages use the SDK compiler.
The current compiler selection is in kernel-kit commit
`1061ab399b31b1fcce41380cc08ce10a2831eece` and SDK commit
`d387777ce218f8b8da13ec7a2f21c78f7e32796d`.

The maintained AArch64 image was assembled through the normal package, kit,
and Twoliter paths on an x86 build host. Its kernel-kit loader source is
based on `6b245f241c857fb29c8fbd98fed382d31185498c`, with the maintained
compiler selection. The actual loader RPM has SHA256
`f105c500f925780ad9bd87569808c5cbc8066d6261f7d99bb5ec79125a81f3ae`.
The normal Linux 6.18 OS disk has SHA256
`e93d46dce069a9d9528628eaaae46432469b8337eefcbcaef0b785e1cb4cefca`.
Its private `us-west-2` AMI is `ami-0acd92a33cd5edce2`.
This image has a distinct identity from the historical experimental image.

### Maintained local checks

All nine local command stages passed, including the firmware matrix,
its controls, and signed TUF repository build and verification.
Twelve fresh firmware cases passed across 13 boots. They cover boot with
and without TPM, wrong firmware enrollment, modified and unsigned kernels,
modified configuration and signatures, absent bootconfig, retry fallback,
vendor certificate revocation, and Linux 6.1 and 6.12.

The Linux 6.1 and 6.12 cases use complete matched OS and DATA images, with
their own kernel modules and compatible filesystem profile. Both reached
Bottlerocket userspace with Secure Boot and TPM measurements. These results
replace neither live firmware tests nor workload qualification.

Six offline dm-verity controls passed on the maintained Linux 6.1.190,
6.12.115, and 6.18.62 images. For each image, `veritysetup verify` returned 0
for the original ROOT bytes and 2 for an independent copy with one changed
bit. Each negative check reported verification failure at position 0.
The original inputs remained unchanged. These regular-file checks do not
establish boot or live qualification.

### Maintained Construct and measured-boot checks

The four Construct cases are `grub-update`, `rust-update`,
`rust-corrupt-root`, and `rust-corrupt-boot`. Each completed family passed
all four cases and all 16 original identity, validation, judgment, and
transition gates.

| Family | Completed cases | Passed gates | Distinct boots | Raw observations | Initial measured boot |
| --- | --- | --- | --- | --- | --- |
| M6g | 4 | 16 | 22 | 725 | 14 PCR replays and 12 predictions passed |
| M7g | 4 | 16 | 22 | 726 | 14 PCR replays and 12 predictions passed |
| M8g | 4 | 16 | 22 | 725 | 14 PCR replays and 12 predictions passed |
| G5g D6 | 4 | 16 | 22 | 727 | 14 PCR replays and 12 predictions passed |

The completed M6g, M7g, M8g, and G5g D6 cases cover installed GRUB consuming
the new payload, Rust booting both releases, rollback, automatic ROOT and BOOT
fault recovery, and a clean updater retry after each fault.
Completed transitions preserved Secure Boot,
firmware trust, installed ESP bytes, and bootconfig. Repeated and quoted
kernel values, a flag, and the requested init log level remained effective.

Each of M6g, M7g, and M8g recorded 549 PASS observations, 158 INFO observations,
and 18 ERROR observations from reboot transports that ended during reboot.
Subsequent distinct boot identities and the original transition gates passed.
M7g also retains one FAIL observation for an initial repository HTTP 403.
Its original retry returned HTTP 200 within 28 seconds, inside the original
120-second window. All final case gates passed. The exact cause of the
initial HTTP 403 is unproved.

The measured-boot results cover one captured initial packaged boot per
family. They do not establish PCR replay or prediction verification after
every reboot. Each completed family has exact cleanup evidence for its four
terminated instances, eight absent EBS volumes, four absent network
interfaces, and removed run grants. Private test AMIs and snapshots remain
retained separately.

The maintained-image G5g attempt D3 ran all four guest cases on
`g5g.2xlarge` in `us-east-1a`. All 16 original identity, validation,
judgment, and transition gates passed across 22 distinct boots and
725 observations. Those observations contain 549 PASS, 158 INFO, and
18 reboot transport ERROR results.

The original D3 matrix remains FAIL. During the fourth case,
`rust-corrupt-boot`, the observer required `SubnetId` after EC2 reported
`shutting-down` and removed the instance's network fields. The observer,
case wrapper, and native process returned 1. Passing guest checks do not
change that original failure into a qualification pass. Independent review
confirmed exact cleanup of all four terminated instances, eight absent
EBS volumes, four absent network interfaces, and four removed run grants.
No D3 measured-boot verification is claimed.

A one-predicate observer fix passed 57 offline checks, including reproduction
of the original failure and root replay. The D5 rerun completed `rust-update`
with 189 observations and `grub-update` with 186 observations. Each case
passed all four gates across six distinct boots and has exact cleanup evidence.

D5 remains FAIL. Its third case, `rust-corrupt-root`, failed before allocation
because its 65-byte run ID exceeded Construct's 63-byte limit. Automatic
cleanup failed at the same parser check. The fourth case did not run.
Source review established that the rejected invocation could not reach
allocation or grant creation. Two original exact-tag queries returned no
instances, but the failed case has no exact cleanup PASS or fresh grant-absence
proof. Passing D5 update cases do not complete the failed matrix.

The fresh D6 attempt used shorter IDs checked against Construct's actual
`RunId` API. On `g5g.2xlarge` in `us-east-1a`, all four cases passed all
16 original identity, validation, judgment, and transition gates across
22 distinct boots and 727 observations. The observations retain 549 PASS,
158 INFO, 18 reboot transport ERROR, and two initial readiness FAIL results.
The original gates passed without reruns. Exact cleanup confirmed four
terminated instances, eight absent EBS volumes, four absent network
interfaces, and four removed run grants. All case processes were drained.

D6 also passed all 14 PCR replays and 12 predictions for one captured
initial packaged boot. That boot recorded `SecureBoot=1` and `SetupMode=0`.
These checks do not establish measured-boot verification after every reboot
or complete the eastern firmware matrix.

D3 and D5 results do not count toward D6, and their failed attempts remain
unchanged. Their orchestration failures are separate from the unproved
Rust 1.99 failure mechanism. Earlier western and eastern attempts retain
their original UNKNOWN verdicts and failure records.

### Native ARM build checks

Native ARM SDK checks, both loader RPM builds, and the unchanged ARM
`static-pods` package check passed. Observed compiler and linker executions
confirm that only the ARM loader selects the private compiler.
The native-produced EFI files differ from the x86-host files beyond their
CodeView identifiers and retain separate artifact identities.

The native-produced ARM EFI passed local boot and refusal controls plus one
live M6g userspace check. The native-produced x86 EFI passed local boot and
refusal controls. These runtime tests substitute only the EFI executable in
existing images. They do not qualify a full kit built on a native ARM host,
the complete firmware matrix, or settings and in-place updates for those
exact EFI files. The native builder and the live test instance have separate
completed cleanup evidence.

### Live firmware checks

The final maintained-image firmware matrix is incomplete. Completed initial
TPM boots on all four families do not complete their remaining firmware cases.

The maintained-image no-TPM cases passed on M6g, M7g, and M8g. Independent
review replayed all 14 host checks and verified all six console checks per
family. Exact cleanup confirmed all three instances terminated and all six
EBS volumes and three network interfaces absent.

The first M6g and M7g invocation stopped before observation while AWS
reported pending instances without complete volume mappings. Those original
UNKNOWN results remain recorded. Continuation on the same instances,
without an extra launch, completed the original no-TPM checks. M8g first
failed local preparation before any instance launch, then passed its new
run. That preparation failure remains recorded.

The maintained `wrong-db` cases on M6g, M7g, and M8g completed their original
900-second observation windows and remain UNKNOWN. Exact instance, volume,
and network-interface cleanup is complete. A separate paired evaluation
passed for all three families as an inference that changed firmware trust
refused the identical bootable image. This inference concerns changed PK,
KEK, and `db` enrollment. It does not isolate `db`, directly observe the
negative guest's volatile `SecureBoot` or `SetupMode`, or establish equality
of complete firmware variable stores. The paired results do not replace the
original UNKNOWN verdicts.

The `kernel-bytes`, `kernel-unsigned`, `config-bytes`, and `config-signature`
refusal cases passed on M6g, M7g, and M8g. The original console captures
satisfy all five predicates for each family and case. They record Secure Boot
and the intended authentication failure, with no `StartImage` or Linux banner
within the original observation window. Each case has exact cleanup evidence
for three terminated instances, six absent EBS volumes, and three absent
network interfaces. All four original native processes exited 0 and were
drained. The final `config-signature` process completed at 05:54 UTC.

The western missing-bootconfig case passed on M6g, M7g, and M8g.
The original first boot on each family omitted the optional
`bootconfig.data` input. All seven console predicates and 13 host predicates
passed per family. Exact cleanup confirmed three terminated instances,
six absent EBS volumes, and three absent network interfaces.
The original process exited 0 and was drained. This result covers initial
boot without the input, not later bootconfig generation or A/B updates.

The western retry-fallback case passed on M6g, M7g, and M8g.
Each family passed the original five first-boot refusal predicates,
six persisted-GPT predicates, seven second-boot console predicates, and
13 host predicates. Both GPT copies recorded zero remaining A-slot tries
and a successful B slot before the same instance restarted.
Each instance then booted BOOT-B and ROOT-B with `SecureBoot=1`,
`SetupMode=0`, and a present TPM.

Exact retry cleanup confirmed three terminated instances, six absent EBS
volumes, and three absent network interfaces. All three temporary GPT
snapshots were deleted, and exact absence checks passed. The original
`RETAIN_FOR_REVIEW` records remain unchanged. Separate completed cleanup
records supersede that historical retention state. No publication snapshot
was deleted. All processes for this case and its cleanup were drained.

The western vendor-certificate revocation case passed on M6g, M7g, and M8g.
Each family passed all five original console predicates for Secure Boot,
the intended authentication failure, and no kernel handoff or Linux banner
within the original observation window. Exact cleanup confirmed three
terminated instances, six absent EBS volumes, and three absent network
interfaces. The original process exited 0 and was drained.

The western matched Linux 6.1 cases passed on M6g, M7g, and M8g. Each
family booted Linux 6.1.190 with `SecureBoot=1`, `SetupMode=0`, and a
present TPM. All seven console checks, 13 host checks, and 18 filesystem
checks passed per family. The filesystem checks bind the kernel modules,
XFS feature profile, mounted DATA volume, and preparation and resize
state to the same boot.

The original filesystem collection failed with exit code 127 because it
ran a shell script through the host's restricted `brush` command dispatcher.
The revised collector interprets the script in the control container and
calls host utilities directly. Collection completed on the same three
instances with their original boot identities, without another launch or
reboot. The original UNKNOWN verdicts and failed collection attempts remain
recorded. Exact cleanup confirmed three terminated instances, six absent
EBS volumes, and three absent network interfaces. All recovery processes
were drained.

The earlier western Linux 6.12 attempt completed at 12:17 UTC. All three
families passed seven console checks and 13 host checks with Secure Boot and TPM.
M7g passed all 18 filesystem checks. M6g and M8g failed only
`filesystem_resized` because their captured unit journals lacked the
required growfs success message. Those original FAIL verdicts remain
recorded. Exact cleanup confirmed three terminated instances, six absent
EBS volumes, and three absent network interfaces. The process exited 0
and was drained. Its exit code does not make the failed cases pass.

A fresh M6g instance on the same AMI reproduced that checker failure.
The boot-scoped growfs journal contained the success message without
`_SYSTEMD_UNIT` or `_SYSTEMD_INVOCATION_ID`. The collector's unit filter
excluded it. On the same boot, `xfs_info` and read-only superblock inspection
agreed on 5,242,368 blocks of 4,096 bytes. Their 21,472,739,328 bytes exactly
matched the DATA partition capacity. All seven console and 13 host checks
passed. This diagnosis does not retroactively supply geometry for the
terminated instances. The original diagnostic FAIL remains recorded.
Revised collection passed all 18 filesystem checks on that same diagnostic
boot. Exact cleanup completed separately. The diagnostic result does not
count as a fresh qualification case.

Fresh western matched Linux 6.12 cases passed on M6g, M7g, and M8g at
13:24 UTC. Each family passed all seven console, 13 host, and 18 filesystem
checks with `SecureBoot=1`, `SetupMode=0`, and a present TPM. The checks
bind kernel modules, XFS compatibility, and the mounted DATA volume's
preparation and resize state to the same boot. Exact cleanup confirmed
three terminated instances, six absent EBS volumes, and three absent network
interfaces. The original process exited 0 and was drained.

The collector and integration test suites exited 0. Their outer wrapper
exited 1 and remains a separate failed process record.

All eleven eastern live firmware cases remain incomplete at this cutoff.
The eastern runner accepted the D6 Construct and initial measured-boot
evidence. The first no-TPM execution started, but this refresh includes no
completed eastern live firmware verdict. Eastern preparation uses the same
published AMIs and complete matched OS and DATA images. Preparation and
admission do not establish live qualification.

Static private firmware publications and the consolidated publication
inventory are complete for `us-west-2` and `us-east-1`. The inventory
records retained static publication evidence. It does not establish a live
firmware result or current provider state.
Earlier no-TPM attempts booted but failed during evidence collection because
a host command was unavailable. Those attempts remain UNKNOWN. Earlier
wrong-enrollment UNKNOWN verdicts also remain unchanged.

The final eastern firmware results and runtime evidence index remain pending.
Local QEMU results and historical images do not supply those results.

### Historical experimental images

The December 3 results apply to the following historical OS disks:

- x86_64 SHA256 `4304943080d7d745e8ee14900d8f4cd9a4466169f42f87d58315718fce630955`.
- AArch64 with Rust 1.98.0 SHA256 `9807709663524402bb616e6cd7f21d2d8e5f05f73ed0537ef5572532956f0b90`.

Their local checks passed package and trust inspection, Secure Boot with and
without TPM, signed Linux 6.1, 6.12, and 6.18 handoff, authentication refusal,
absent bootconfig, retry exhaustion, vendor revocation, and offline dm-verity
verification. A kernel handoff using a shared root image does not qualify
that kernel series' modules or workload.

The x86 image passed four Construct cases across 725 observations and
22 boots. The experimental ARM image passed four cases on each of M6g, G5g,
M7g, and M8g, totaling 2,900 observations and 88 boots. The ARM observations
contain 2,196 PASS, 632 INFO, and 72 reboot transport ERROR results.
All selected runs passed their validation, judgment, and transition gates.
Each initial Rust boot passed 14 PCR replays and 12 Twoliter predictions.

The historical ARM tests used `m6g.large`, `m7g.medium`, and `m8g.medium`.
Successful G5g runs used `g5g.xlarge` across two availability zones and
`g5g.2xlarge` for BOOT corruption recovery. Earlier capacity failures remain
UNKNOWN. Some attempt wrappers reported resource-inventory errors.
A final provider check confirmed all 16 selected instances terminated and
all 32 exact EBS volumes and 16 network interfaces were absent.

The original ARM image built with Rust 1.99 stopped after
`BRBOOT SecureBoot=1` on all four families. Matched SDK and official Rust 1.99
controls also failed to reach userspace during bounded observations.
The unchanged loader source boots with Rust 1.98.0. These results establish
a compiler-dependent compatibility problem. The precise Rust 1.99 failure
mechanism remains unproved. The failed attempts remain separate from passing
runs. Historical successes do not transfer to the maintained image.

Account-managed SSM automation installed Chronicle in control containers.
The retained installer has no explicit host bootloader, trust, settings,
updater, or reboot operation, and subsequent host assertions match.
The downloaded RPM and historical default SSM document version are unbound,
so the control-container environment is not fully pinned. Those external
commands are excluded from the Construct observation counts.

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
The G5g boot tests do not establish GPU workload support. KMS and ACM PCA
signing paths are not qualified by these local signing profiles.
Source tests, hand-assembled probe images, and earlier AMIs do not replace
tests of the final SDK-built package and assembled image. No result here
establishes passing CI or merge readiness for the five draft pull requests.
