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
The historical private Rust 1.98 tests do not establish SDK release readiness.
Current source uses the normal SDK compiler on both architectures.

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
The execution results below preserve each original verdict.

## Qualification status

The current source and package results below were reviewed on December 9,
2026 at 04:28 UTC. Complete normal-SDK kit and image builds, native ARM host
qualification, and the final runtime matrix are still in progress.
All five pull requests remain drafts; no passing remote CI is claimed.

### Normal compiler and certificate ownership

Kernel-kit commit `b768707981a5f1ccb501dfea671e17aef1a8853f` makes the
certificate chain borrow its signer and vendor certificates. Signature and
revocation checks finish while the certificate owners remain in scope.
The private chain no longer clones the signer or returns owned certificates
through the verification result. The public verified-kernel interface and
policy outcomes remain unchanged.

SDK commit `68db9a708e0abc0dec77ec479de475d0baf6790d` removes the separate
Rust 1.98 installation. Both loader RPMs use the normal Rust 1.99.1 SDK
compiler, UEFI target libraries, and `rust-lld`. Normal Rust bootstrap
archives remain intact. The SDK source tree equals the earlier normal-UEFI
SDK tree at `302118e20458c9b4d7e7352ed818a692b3f9bfa0`.

The ownership change booted on a live M6g instance using the complete
official upstream Rust 1.99.1 compiler distribution. This controlled
experiment changed only the EFI loader on the original disk. SSM became
Online, the runtime ESP and kernel hashes matched the frozen inputs, and
the guest reported SecureBoot=1, SetupMode=0, and integrity lockdown.
The original source and the boxed-CMS candidate failed the same observation
contract. The successful instance, both EBS volumes, and its network
interface have been removed; the private AMI and snapshots are retained.

This result establishes a successful source-level ownership change on that
firmware. It does not establish the exact earlier fault instruction,
usable firmware stack capacity, or a complete normal-SDK image result.
The retained console reached Bottlerocket userspace. Its kubelet failure
was separately traced to a missing cluster endpoint in the isolated test's
kubeconfig; no Kubernetes node-join result is claimed.

On the x86 build host, `make sdk` and `make test-uefi` passed. Loader
formatting, 46 production tests, host and both firmware-target Clippy
checks, both release builds, and the retained dependency-policy check
passed. Baseline and candidate probes each passed 56 tests and produced
identical outcomes for all 17,019 policy inputs. The exact outcome TSV has
SHA256 `db1493198f878dc43aa792352ab6593c7fdc960f904744e7f24472552d961c1f`.

Both normal-SDK loader RPMs then passed their ordinary package wrappers.
Each build observed 25 rustc processes and bound Cargo, rustc, rustdoc,
loaded compiler and LLVM libraries, and actual child linker execution to
the tested SDK. The resulting artifacts are:

| Architecture | Loader RPM SHA256 | Extracted EFI SHA256 |
| --- | --- | --- |
| AArch64 | `8311b8383f736d4c2399214e9e1bf6dc229c1c6f27b8c4a504d569ca40667976` | `93003f40781a97094f64c5c30a7d9639e3bb0d5f08ddbce895844d6f9ace3529` |
| x86_64 | `0a9f69184b4bc739d44d9de2baaaf5d629b05925bdc020cb83e11e08380b2235` | `b015fa9a092362418bedbfee36197f972b6e86cc9071eecfbd83f69eba719c39` |

The first ARM package observer rejected the imported SDK's changed Docker
manifest ID. Inspection proved that the import preserved the exact
configuration and ordered compressed-layer bytes. Fresh observed builds
passed after the observer verified that equivalence. The initial rejection
remains a failed attempt. The packaged EFI files above have not inherited
the separate upstream-compiler M6g boot result.

The cold native ARM SDK build and final Twoliter build are running on a new
ARM host. The first SDK attempt failed because a root-private checkout
copied mode-0700 helpers into a container running as an unprivileged
builder. A fresh checkout uses normal public-source modes, checked before
the build, while private evidence remains private. The corrected run passed
that boundary and continues through the ordinary SDK build. No SDK source
change was required for that runner failure.

### Build-tool and shutdown fixes

Twoliter head `445158fc9280241ae6d660cadbf8fbfcebbdf782` includes runtime
manifest selection for OCI indexes containing attestations, a separate
Pipesys worker process with explicit readiness, dependency-policy fixes,
and verified HTTPS readiness for the registry fixture.

The final ordinary `make build` passed formatting, Clippy, dependency
license/bans/source checks, attribution, release compilation, 711 release
tests, and all 20 integration tests. The release run reported 56 ignored
tests. A separate full dependency-policy check, including advisories,
passed against the retained advisory snapshot without new exceptions.

The final CLI passed actual registry update and fetch operations with both
descriptor orders, selecting the same runtime manifest and verifying all
142 extracted entries. The baseline CLI failed on the attestation entry.
The installed Pipesys CLI passed its process and descriptor lifecycle
checks. The installed PCR tool reproduced the retained ARM and x86 disk
predictions exactly; these comparisons add no live TPM measurement.

The previous full build's TLS failure is retained. A delayed registry
reproduced the old fixture's connection reset. The corrected fixture waits
for a verified HTTPS response and has eleven focused controls covering
readiness, rejection, deadlines, diagnostics, and exact container cleanup.
The original incidental reset mechanism remains unobserved.

Core-kit commit `72c1a53e4e6345eeb21415547080761954b5b806` executes mdadm's
shutdown cleanup directly. Native ARM and x86 shutdown checks passed, as
did all four affected upgrade/downgrade and corrupt-root reruns on their
bound earlier artifacts. Those reruns preserve their actual image
identities and do not qualify the new normal-SDK images.

[Construct PR #44](https://github.com/piyush-awslab/bottlerocket-construct/pull/44)
retains update-repository response headers and bodies. Real HTTP 200 and
403 controls and the four live reruns passed. The discarded historical
403 response cannot be recovered, so its original cause remains unproved.

## Historical maintained-image results

The following maintained-image results were reviewed through December 4,
2026 at 17:08 UTC and belong to the earlier Rust 1.98 artifacts.
The selected maintained-image runtime executions are complete on M6g, M7g,
M8g, and G5g. All eleven firmware cases per family have reviewed outcomes
and exact cleanup evidence. The original wrong-enrollment verdicts remain
UNKNOWN on all four families, with separate paired inference results.
Completion of the selected executions does not establish an all-PASS
qualification or SDK release readiness.

The maintained image passed all four Construct cases and initial
measured-boot checks on M6g, M7g, M8g, and G5g D6. D3 and D5 remain FAIL.
Measured-boot verification covers one initial packaged boot per family.
The earlier western filesystem failures and diagnostic failure remain
recorded separately from the completed matched-kernel results.

The retained remote inspection at 16:53 UTC confirmed that all five pull
requests were open drafts. It does not establish passing CI.

### Maintained compiler and image

The earlier SDK installed the complete official Rust 1.98.0 distribution
with its matching LLVM and AArch64 UEFI standard library under
`/usr/libexec/rust-uefi`.
The loader package selected that compiler only when `_cross_arch` was
`aarch64`. The x86 loader and ordinary packages used the SDK compiler.
That historical compiler selection is in kernel-kit commit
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
or establish any other firmware case.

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

The maintained-image firmware matrix has the following completed outcomes.
The western column applies separately to M6g, M7g, and M8g. The eastern
column applies to G5g. Initial TPM boot and measurement results are recorded
above and are separate from these eleven cases.

| Case | Western outcome | Eastern outcome |
| --- | --- | --- |
| 1 `packaged-no-tpm` | PASS | PASS |
| 2 `wrong-db` | UNKNOWN, separate paired inference PASS | UNKNOWN, separate paired inference PASS |
| 3 `kernel-bytes` | PASS | PASS |
| 4 `kernel-unsigned` | PASS | PASS |
| 5 `config-bytes` | PASS | PASS |
| 6 `config-signature` | PASS | PASS |
| 7 `missing-bootconfig` | PASS | PASS |
| 8 `retry-fallback` | PASS | PASS |
| 9 `vendorcert-dbx` | PASS | PASS |
| 10 `kernel-6.1` | PASS | PASS |
| 11 `kernel-6.12` | PASS | PASS |

Completed case reviews include exact instance, volume, and network-interface
cleanup. Retry-fallback also has separate temporary-snapshot cleanup
records. These outcomes retain the original failed and UNKNOWN attempts
described below.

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

The eastern no-TPM case passed all six console and 14 host checks on G5g.
Exact instance, volume, and network-interface cleanup completed. A
supplementary shutdown capture reports `mdadm.shutdown` exit 127.
Baseline equivalence remains unproved, so this result makes no broader
clean-shutdown claim.

The eastern `wrong-db` case completed its original observation window
without reaching the loader or Linux and retains its UNKNOWN verdict.
A separate paired evaluation passed as an inference that changed PK, KEK,
and `db` enrollment refused the identical bootable image. It does not
isolate `db`. The negative guest's volatile `SecureBoot` and `SetupMode`
remain unobserved, and paired Boot-variable equality is unproved.
The inference does not replace the original diagnostic result.

The eastern `kernel-bytes`, `kernel-unsigned`, `config-bytes`, and
`config-signature` cases passed all five original console predicates per
case. The captures record `SecureBoot=1` and the intended authentication
failure before kernel handoff or Linux startup. Exact cleanup completed
for every case. Cleanup of wrong-enrollment and these four refusal cases
used supplementary force termination after their original outcomes were
recorded. Cleanup completion does not establish graceful guest shutdown.

The eastern missing-bootconfig case passed all seven console and 13 host
checks. The published PRIVATE input omitted optional `bootconfig.data`,
and the initial boot reached userspace with Secure Boot and TPM.
Exact cleanup completed. This case covers the first boot without the
input, not later bootconfig generation or an update.

The eastern retry-fallback case passed five first-boot refusal predicates,
six persisted-GPT predicates, seven second-boot console predicates, and
13 host predicates. Both GPT copies recorded zero A-slot tries and a
successful B slot before the same instance restarted. The instance then
booted BOOT-B and ROOT-B with Secure Boot and TPM. Exact instance, volume,
and network-interface cleanup completed. Separate cleanup deleted the
exact temporary GPT snapshot and verified its absence. The original
`RETAIN_FOR_REVIEW` record remains unchanged.

The eastern vendor-certificate revocation case passed all five original
console predicates on G5g. The capture records `SecureBoot=1` and refusal
because the signing certificate is revoked by firmware `dbx`. No kernel
handoff or Linux startup appeared within the original observation window.
Exact cleanup completed after supplementary force termination. This
cleanup does not establish graceful guest shutdown.

The eastern matched Linux 6.1.190 and 6.12.115 cases each passed all seven
console checks, 13 host checks, and 18 filesystem checks on G5g. Each
recorded `SecureBoot=1`, `SetupMode=0`, and a present TPM. The filesystem
checks bind the kernel modules, XFS feature profile, mounted DATA volume,
and preparation and resize state to the same original boot.
Exact cleanup confirmed each instance terminated and both EBS volumes and
its network interface absent. Neither case needed supplementary force
termination. Their original runners and reviewers exited 0 and were drained.

Static private firmware publications and the consolidated publication
inventory are complete for `us-west-2` and `us-east-1`. The inventory
records retained static publication evidence. It does not establish a live
firmware result or current provider state.
Earlier no-TPM attempts booted but failed during evidence collection because
a host command was unavailable. Those attempts remain UNKNOWN. Earlier
wrong-enrollment UNKNOWN verdicts also remain unchanged.

The reviewed runtime evidence index maps all 20 x86 baseline rows to the
four ARM families. Its 80 cells include four x86 BIOS exclusions and shared
evidence, so they are not a count of independent boots. The index preserves
all original verdicts and separates completed execution from SDK release
readiness. Local QEMU results and historical images do not supply live
case outcomes.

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
