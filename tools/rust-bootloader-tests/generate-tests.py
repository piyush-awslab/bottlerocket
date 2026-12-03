#!/usr/bin/env python3
import argparse
import json
import re
from pathlib import Path
import shutil
import tomllib

parser = argparse.ArgumentParser()
parser.add_argument("--construct-repo", required=True, type=Path)
parser.add_argument("--output", required=True, type=Path)
parser.add_argument("--source-version", required=True)
parser.add_argument("--target-version", required=True)
parser.add_argument("--variant", required=True)
parser.add_argument("--arch", choices=["x86_64", "aarch64"], default="x86_64")
parser.add_argument("--payload-manifest", required=True, type=Path)
args = parser.parse_args()
SOURCE_VERSION = args.source_version
TARGET_VERSION = args.target_version
INSTANCE_TYPE = {"x86_64": "m6i.large", "aarch64": "m6g.large"}[args.arch]
if SOURCE_VERSION == TARGET_VERSION:
    parser.error("The source and target versions must differ.")
OUT = args.output.resolve()
OUT.mkdir(parents=True, exist_ok=True)
(OUT / "inputs").mkdir(exist_ok=True)
shutil.copyfile(args.payload_manifest, OUT / "inputs/staged-payload.json")
CONSTRUCT = args.construct_repo.resolve()
REPO = OUT / "test-repo"
REPO.mkdir(exist_ok=True)
payload_path = OUT / "inputs/staged-payload.json"
STAGED_PAYLOAD = json.loads(payload_path.read_text()) if payload_path.exists() else {}
shutil.copyfile(CONSTRUCT / "allowlist.toml", REPO / "allowlist.toml")
shutil.copytree(CONSTRUCT / "docs/noise", REPO / "docs/noise", dirs_exist_ok=True)
(REPO / "coverage").mkdir(exist_ok=True)
(REPO / "tests").mkdir(exist_ok=True)
shutil.copyfile(CONSTRUCT / "tests/vars.toml", REPO / "tests/vars.toml")

MATRIX = {
    "grub-parameters": [
        ("original", SOURCE_VERSION, "A", None),
        ("rebooted", SOURCE_VERSION, "A", {"action": "reboot"}),
    ],
    "rust-parameters": [
        ("integrated", TARGET_VERSION, "A", None),
        ("rebooted", TARGET_VERSION, "A", {"action": "reboot"}),
    ],
    "grub-update": [
        ("original", SOURCE_VERSION, "A", None),
        ("configured", SOURCE_VERSION, "A", {"action": "reboot"}),
        ("upgraded", TARGET_VERSION, "B", {"action": "update", "to": TARGET_VERSION}),
        ("rolled-back", SOURCE_VERSION, "A", {"action": "rollback"}),
        ("upgraded-again", TARGET_VERSION, "B", {"action": "update", "to": TARGET_VERSION}),
        ("downgraded", SOURCE_VERSION, "A", {"action": "update", "to": SOURCE_VERSION}),
    ],
    "rust-update": [
        ("packaged", TARGET_VERSION, "A", None),
        ("configured", TARGET_VERSION, "A", {"action": "reboot"}),
        ("downgraded", SOURCE_VERSION, "B", {"action": "update", "to": SOURCE_VERSION}),
        ("rolled-back", TARGET_VERSION, "A", {"action": "rollback"}),
        ("downgraded-again", SOURCE_VERSION, "B", {"action": "update", "to": SOURCE_VERSION}),
        ("upgraded", TARGET_VERSION, "A", {"action": "update", "to": TARGET_VERSION}),
    ],
    "rust-corrupt-root": [
        ("packaged", TARGET_VERSION, "A", None),
        ("configured", TARGET_VERSION, "A", {"action": "reboot"}),
        ("downgraded", SOURCE_VERSION, "B", {"action": "update", "to": SOURCE_VERSION}),
        ("recovered", SOURCE_VERSION, "B", {"action": "reboot"}),
        ("retried", TARGET_VERSION, "A", {"action": "update", "to": TARGET_VERSION}),
    ],
}
MATRIX["rust-corrupt-boot"] = MATRIX["rust-corrupt-root"].copy()


def value(item):
    if isinstance(item, dict):
        return "{ " + ", ".join(f"{k} = {value(v)}" for k, v in item.items()) + " }"
    return json.dumps(item)


def check(boot, ident, purpose, argv, expect=None, context="host", **extra):
    entry = {
        "boot": boot,
        "id": ident if "filled-by" in extra else f"{boot}-{ident}",
        "kind": "functional",
        "purpose": purpose,
        "context": context,
        **({"argv": argv} if argv else {}),
        "expect": expect if expect is not None else {"exit": 0},
        **extra,
    }
    return "\n[[check]]\n" + "\n".join(f"{k} = {value(v)}" for k, v in entry.items()) + "\n"


for name, boots in MATRIX.items():
    if name.startswith("rust-corrupt-") and not STAGED_PAYLOAD:
        shutil.rmtree(REPO / "tests" / name, ignore_errors=True)
        continue
    updates = not name.endswith("-parameters")
    directory = REPO / "tests" / name
    directory.mkdir(exist_ok=True)
    (directory / "user-data.toml").unlink(missing_ok=True)
    text = (
        f'format = 1\nname = "{name}"\n'
        'summary = "Preserve Secure Boot, boot parameters and the ESP through real A/B transitions."\n'
        'covers = ["release"]\nvariants = ["aws-k8s-1.37"]\n'
        f'arches = {json.dumps([args.arch])}\n'
        'host = "changes-host"\nbaseline = false\n'
        + ('logic = "ab-update"\n' if updates else '')
        +
        f'[instance]\n{args.arch} = {json.dumps(INSTANCE_TYPE)}\n'
    )
    for boot, version, bank, transition in boots:
        text += f'\n[[boot]]\nid = "{boot}"\nwithin-s = 1800\nexpect-version = "{version}"\n'
        if transition:
            text += f"by = {value(transition)}\n"
    first = boots[0][0]
    text += check(first, "params-set", "Merge probe values through the API while retaining image defaults.",
                  ["apiclient", "set", "--json", json.dumps({
                      "boot": {"kernel": {"cloud.probe": ["two words", "second"], "cloud.flag": []},
                               "init": {"systemd.log_level": ["notice"]}}
                  })], context="control", kind="provision")
    for ident, purpose, expectation, context in [
        ("repo-closed", "The repository rejects this node before its run grant.", {"exit": 0, "stdout-matches": "^403\\n$"}, "control"),
        ("repo-open", "The run grant permits this node to read the repository.", {"exit": 0, "stdout-matches": "^200\\n$"}, "control"),
        ("root-trusted", "The host trusts the exact TUF root used for both releases.", {"exit": 0, "stdout-matches": "^${repo.root-sha512}\\s"}, "host"),
        ("repo-reachable", "The updater reads the repository manifest.", {"exit": 0, "json-path": "$.available_updates", "matches": "|".join(re.escape(json.dumps(version)) for version in [SOURCE_VERSION, TARGET_VERSION])}, "control"),
    ]:
        if updates:
            text += check(first, ident, purpose, None, expectation, context, **{"filled-by": "ab-update"})
    text += check(first, "esp-copy", "Save the installed ESP before updates.",
                  ["dd", "if=/dev/disk/by-partlabel/EFI-SYSTEM", "of=/local/update-proof-${run.short}.esp", "conv=fsync", "status=none"],
                  kind="provision")
    text += check(first, "machine-id", "Save the machine identity.",
                  ["cat", "/etc/machine-id"], {"exit": 0, "stdout-matches": "^[0-9a-f]{32}\\n$"}, capture="machine_id")
    for boot, version, bank, transition in boots:
        if boot == first and name == "rust-update":
            text += check(boot, "measured-pcrs", "Record every PCR needed for the initial packaged-image comparison.",
                          ["cat", *[f"/sys/class/tpm/tpm0/pcr-sha256/{pcr}" for pcr in
                                    [0, 2, 3, 4, 5, 6, 7, 9, 10, 11, 12, 13, 14, 15]]])
            text += check(boot, "measured-eventlog-sha256", "Record the digest of the binary TPM event log.",
                          ["sha256sum", "/sys/kernel/security/tpm0/binary_bios_measurements"])
            text += check(boot, "measured-eventlog", "Retain the complete binary TPM event log as base64.",
                          ["base64", "-w", "0", "/sys/kernel/security/tpm0/binary_bios_measurements"])
        text += check(boot, "esp-unchanged", "The installed loader partition remains byte-identical.",
                      ["env", "LC_ALL=C", "comm", "--nocheck-order", "--total", "-123", "/dev/disk/by-partlabel/EFI-SYSTEM", "/local/update-proof-${run.short}.esp"],
                      {"exit": 0, "stdout-matches": "^0\\t0\\t[1-9][0-9]*\\ttotal\\n$"})
        text += check(boot, "esp-hash", "Record the complete installed ESP digest.",
                      ["sha256sum", "/dev/disk/by-partlabel/EFI-SYSTEM"])
        text += check(boot, "bank-success", "The expected slot is active and marked successful.",
                      ["signpost", "status"],
                      {"exit": 0, "stdout-matches": rf"(?s)Set {bank}:[^\n]*tries_left=0 successful=true\n.*?Active:\s+Set {bank}\n"})
        text += check(boot, "boot-part", "The selected BOOT partition matches the active slot.",
                      ["findmnt", "-no", "PARTLABEL", "/boot"],
                      {"exit": 0, "stdout-trimmed-equals": f"BOTTLEROCKET-BOOT-{bank}"})
        for ident, byte in [("SecureBoot", "01"), ("SetupMode", "00")]:
            text += check(boot, ident.lower(), f"The {ident} variable retains its expected value.",
                          ["od", "-An", "-tx1", f"/sys/firmware/efi/efivars/{ident}-8be4df61-93ca-11d2-aa0d-00e098032b8c"],
                          {"exit": 0, "stdout-matches": rf"\b{byte}\s*$"})
        text += check(boot, "same-machine", "The machine identity survives the transition.",
                      ["grep", "-x", "-F", "${capture.machine_id}", "/etc/machine-id"])
        text += check(boot, "bootconfig", "Repeated and quoted kernel values, the flag, and init parameter reach Linux.",
                      ["cat", "/proc/bootconfig"],
                      {"exit": 0} if boot == first else
                      {"exit": 0, "stdout-matches": r'(?s)init.systemd.log_level = "notice".*kernel.cloud.flag = "".*kernel.cloud.probe = "two words", "second"'})
        text += check(boot, "command-line", "Linux receives the bootconfig arguments and selected slot UUID.",
                      ["cat", "/proc/cmdline"],
                      {"exit": 0, "stdout-matches": r"PARTNROFF=1.*PARTNROFF=2"} if boot == first else
                      {"exit": 0, "stdout-matches": r'(?s)cloud.flag cloud.probe="two words" cloud.probe=second.*PARTNROFF=1.*PARTNROFF=2.*systemd.log_level=notice'})
        text += check(boot, "slot-uuid", "Record the disk partition UUIDs for the command-line comparison.",
                      ["lsblk", "-o", "NAME,PARTLABEL,PARTUUID,MOUNTPOINT"])
        text += check(boot, "init-effective", "The configured init log level is effective.",
                      ["systemctl", "log-level"],
                      {"exit": 0, "stdout-trimmed-equals": "info" if boot == first else "notice"})
        text += check(boot, "retained-settings", "The API retains the settings used by every boot.",
                      ["apiclient", "get", "settings.boot"],
                      {"exit": 0, "stdout-matches": r'(?s)"cloud.flag": \[\].*"cloud.probe": \[\s*"two words",\s*"second"\s*\]'},
                      "control")
        text += check(boot, "migrator", "The datastore migration succeeds.",
                      ["systemctl", "show", "-p", "Result", "--value", "migrator.service"],
                      {"exit": 0, "stdout-trimmed-equals": "success"})
        text += check(boot, "firmware-trust", "Record PK, KEK and db digests.",
                      ["sha256sum", "/sys/firmware/efi/efivars/PK-8be4df61-93ca-11d2-aa0d-00e098032b8c",
                       "/sys/firmware/efi/efivars/KEK-8be4df61-93ca-11d2-aa0d-00e098032b8c",
                       "/sys/firmware/efi/efivars/db-d719b2cb-3d3a-4596-a3bc-dad00e67656f"])
        text += check(boot, "tpm-pcrs", "Record the boot and command-line PCRs after this transition.",
                      ["cat", "/sys/class/tpm/tpm0/pcr-sha256/4", "/sys/class/tpm/tpm0/pcr-sha256/9"])
        text += check(boot, "persisted-bootconfig", "Record the opaque bootconfig file retained outside the slots.",
                      ["sha256sum", "/var/lib/bottlerocket/bootconfig.data"])
        if name in {"rust-corrupt-root", "rust-corrupt-boot"} and boot == "downgraded":
            corrupt_part = "ROOT" if name == "rust-corrupt-root" else "BOOT"
            corrupt_device = f"/dev/disk/by-partlabel/BOTTLEROCKET-{corrupt_part}-A"
            fault = STAGED_PAYLOAD[corrupt_part]["fault"]
            text += check(boot, "stage-lock", "Select the new version for the corruption trial.",
                          ["apiclient", "set", f"updates.version-lock={TARGET_VERSION}", "updates.ignore-waves=true"], context="control", kind="provision")
            text += check(boot, "stage-check", "The updater chooses the intended target.",
                          ["apiclient", "update", "check"],
                          {"exit": 0, "json-path": "$.chosen_update.version", "equals": TARGET_VERSION}, "control", kind="provision")
            text += check(boot, "stage-apply", "The real updater writes and activates slot A before fault injection.",
                          ["apiclient", "update", "apply"], context="control", kind="provision", **{"timeout-s": 1200})
            text += check(boot, "stage-flags", "The staged slot has one retry and is not successful.",
                          ["signpost", "status"],
                          {"exit": 0, "stdout-matches": r"Set A:.*priority=2 tries_left=1 successful=false"})
            for part, payload in STAGED_PAYLOAD.items():
                saved = f"/local/update-proof-${{run.short}}-staged-{part}"
                text += check(boot, f"staged-{part.lower()}-copy",
                              f"Read the exact {part} archive length from the staged slot.",
                              ["dd", f"if=/dev/disk/by-partlabel/BOTTLEROCKET-{part}-A",
                               f"of={saved}", "bs=1M", "iflag=count_bytes",
                               f"count={payload['raw_bytes']}", "conv=fsync", "status=none"])
                text += check(boot, f"staged-{part.lower()}-matches",
                              f"The staged {part} bytes match the signed final update archive.",
                              ["sha256sum", saved],
                              {"exit": 0, "stdout-matches": f"^{payload['raw_sha256']}\\s"})
                text += check(boot, f"staged-{part.lower()}-remove",
                              "Remove the temporary staged-payload copy.",
                              ["rm", "-f", saved], kind="provision")
            text += check(boot, "corruption-before", "Record the staged partition before the single-bit fault.",
                          ["sha256sum", corrupt_device])
            text += check(boot, "hash-before", "Record the staged verity tree before fault injection.",
                          ["sha256sum", "/dev/disk/by-partlabel/BOTTLEROCKET-HASH-A"])
            magic_argv = ["od", "-An", "-tx1", f"-j{fault['offset']}",
                          f"-N{len(bytes.fromhex(fault['before']))}", corrupt_device]
            text += check(boot, "magic-before", "Confirm the actual staged filesystem magic from the archive manifest.",
                          magic_argv, {"exit": 0, "stdout-matches": rf"^\s*{fault['before']}\s*$"})
            text += check(boot, "corrupt-slot", f"Flip one bit of the inactive {corrupt_part}-A filesystem magic.",
                          ["dd", f"of={corrupt_device}", "bs=1", f"seek={fault['offset']}", "count=1", "conv=notrunc,fsync", "status=none"],
                          kind="provision", stdin=fault["stdin"])
            text += check(boot, "magic-after", "Confirm the exact one-bit change described by the archive manifest.",
                          magic_argv, {"exit": 0, "stdout-matches": rf"^\s*{fault['after']}\s*$"})
            text += check(boot, "corruption-after", "Record the staged partition after the single-bit fault.",
                          ["sha256sum", corrupt_device])
            text += check(boot, "hash-unchanged", "The staged verity tree remains unchanged.",
                          ["sha256sum", "/dev/disk/by-partlabel/BOTTLEROCKET-HASH-A"])
        if name in {"rust-corrupt-root", "rust-corrupt-boot"} and boot == "recovered":
            text += check(boot, "retry-exhausted", "The failed slot consumed its retry without being marked successful.",
                          ["signpost", "status"],
                          {"exit": 0, "stdout-matches": r"Set A:.*tries_left=0 successful=false"})
    text += check(boots[-1][0], "remove-copy", "Remove this run's ESP copy.",
                  ["rm", "-f", "/local/update-proof-${run.short}.esp"], kind="provision")
    text = text.replace('"aws-k8s-1.37"', json.dumps(args.variant))
    tomllib.loads(text)
    (directory / "test.toml").write_text(text)
    (directory / "README.md").write_text(
        "This run-owned Construct definition records real updater transitions, slot flags, "
        "boot parameters, firmware trust and unchanged ESP contents. It does not replace the loader on an installed ESP.\n"
    )

(OUT / "matrix.json").write_text(json.dumps(MATRIX, indent=2) + "\n")
print(REPO)
