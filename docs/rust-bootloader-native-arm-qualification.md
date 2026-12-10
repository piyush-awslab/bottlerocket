# Native ARM qualification at 2026-12-10T00:14:51.929063+00:00

The goal is a minimal Rust UEFI loader for fresh Bottlerocket images that
preserves Secure Boot, `settings.boot.*`, Twoliter bootconfig, and A/B updates.
This appendix records native ARM results for that change.
The [loader documentation](rust-bootloader.md) remains its dated historical
snapshot of December 9, 2026, at 09:15 UTC.

Qualification snapshot.
The metadata capture spans 2026-12-10T00:15:22.969524+00:00 through 2026-12-10T00:15:23.109482+00:00.
The [evidence index](rust-bootloader-native-arm-evidence-index.json) records
exact source, build, case-state, and root-review identities.
Its relative record names identify retained local evidence.
They are not public download locations, and raw runtime receipts remain local.
The capture reads records sequentially and does not claim an atomic snapshot.

The root review accepted all 16 Construct cases on 16 distinct instances
across M6g, M7g, M8g, and G5g, with 88 distinct boots.
Each family passed `grub-update`, `rust-update`, `rust-corrupt-root`,
and `rust-corrupt-boot`.
Acceptance includes the original identity, validation, recorded judgement,
transition, and exact cleanup checks.
These cases cover boot settings, persistent bootconfig, update compatibility,
rollback, downgrade, and recovery from staged BOOT and ROOT faults.
The index preserves each selected run and its accepted gate records.

Four separate initial proofs passed, one captured boot per family.
These four boots are included in the 88 Construct boots.
Each passed 18 filesystem checks, 13 runtime checks, 14 PCR replays,
and 12 image predictions.
These proofs do not establish PCR prediction parity on every later boot.
The first normal G5g Construct attempt remains UNKNOWN after an SSM
`DeliveryTimedOut` result.
The selected second attempt passed the unchanged suite.

The additional firmware matrix has 40 accepted cases,
4 completed UNKNOWN cases, and 0 pending cases.
It contains 11 cases on each family.
It excludes the four initial packaged-TPM proofs and the x86 BIOS case.
UNKNOWN means the original acceptance predicate was not established.
It does not count as an accepted case.

| Additional case | M6g | M7g | M8g | G5g |
| --- | --- | --- | --- | --- |
| packaged-no-tpm | Accepted | Accepted | Accepted | Accepted |
| kernel-bytes | Accepted | Accepted | Accepted | Accepted |
| kernel-unsigned | Accepted | Accepted | Accepted | Accepted |
| config-bytes | Accepted | Accepted | Accepted | Accepted |
| config-signature | Accepted | Accepted | Accepted | Accepted |
| missing-bootconfig | Accepted | Accepted | Accepted | Accepted |
| retry-fallback | Accepted | Accepted | Accepted | Accepted |
| vendorcert-dbx | Accepted | Accepted | Accepted | Accepted |
| kernel-6.1 | Accepted | Accepted | Accepted | Accepted |
| kernel-6.12 | Accepted | Accepted | Accepted | Accepted |
| wrong-db | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN |

The index binds every completed case to its root review and the original
case-state hash.
A producer's PASS alone does not establish root acceptance.
Changed kernel and configuration fixtures are derivatives of the ordinary
images, bound by their own publication and case records.
The index does not assert that those derivative bytes equal the base image.
All original failed and UNKNOWN attempts retain their historical verdicts.

The native build uses the normal SDK on `linux/arm64`, with Rust 1.99.1
at compiler commit `58cf8f9c35b355199727627d07ae34a4e2846d67`
and LLVM 23.1.1.
The index records the SDK image and registry identities, compiler and linker
hashes, and both UEFI target-library manifests.
The loader comes from kernel-kit commit
`b768707981a5f1ccb501dfea671e17aef1a8853f`.
Its full-kit binding records exact reuse of the observed loader RPM and
packaged EFI.
The final kit did not run a second observed compilation.
The packaged EFI and each image's subsequently signed EFI have separate
identities in the index.

Four ordinary native `aws-k8s-1.37` builds passed offline inspection.
They contain GRUB source release 1.70.0 and Rust target release 1.70.1
with Linux 6.18, 6.1, or 6.12.
The index records source commits, resolved dependencies, both complete kits,
compressed archives, raw images, ESPs, kernels, and signed EFI files.
These artifact identities are metadata-bound in this appendix.
The documentation pass checked captured records and their hash relationships.
It did not reread image, RPM, or EFI payloads, or replay qualification tests.
Runtime acceptance comes from the named root reviews.

Exact cleanup reviews record absence of 4 temporary
retry GPT snapshots.
The index records each snapshot and the later cleanup review separately.
Original case states retain `snapshot_cleanup=RETAIN_FOR_REVIEW` because
those records are frozen.
Their historical labels do not override subsequent absence observations.
Private baseline and publication AMIs and snapshots remain intentionally
retained.
The cleanup claims cover the named resources, not all cloud resources.

Retry fallback proves the first rejection, exhausted A retries in both GPT
copies, and an explicit same-instance restart into B.
The observations do not exclude an intervening automatic B boot.
PRIVATE bit 57 is clear at publication and set in the stopped snapshot.
That bounds the change to the intervening period.
The exact writer and timing remain unobserved.
The 88 Construct boots separately establish the recorded update behavior.

Generic `No bootable device` messages and missing loader markers do not
establish explicit firmware authentication rejection.
The completed G5g `wrong-db` attempt has 43 observations, including
41 generic messages and two empty observations, with no explicit refusal.
The separate observer recovered 26 transport frames, but its target
diagnostic remains UNKNOWN.
It did not recover an `EFI_STATUS` or prove the actual authentication cause.
Neither paired inference nor successful transport upgrades an UNKNOWN case.

The certificate ownership change remedies the observed A01 boot behavior.
The exact historical fault instruction and mechanism remain unproved.
The evidence does not establish stack overflow or a compiler defect.
The indexed historical failure audit retains its own dated scope.

In-place A/B updates preserve the installed ESP.
Existing GRUB installations therefore retain GRUB.
These results use private test keys.
Standalone `aws-k8s-1.37` on G5g does not qualify GPU workloads or EKS.
The appendix makes no production-signing, KMS, ACM PCA, EKS node-join,
conformance, ESP migration, power-loss recovery, remote CI, or
merge-readiness claim.
