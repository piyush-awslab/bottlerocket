#!/usr/bin/env python3
import argparse
import hashlib
import json
from pathlib import Path
import re

parser = argparse.ArgumentParser()
parser.add_argument("run_directory", type=Path)
parser.add_argument("--suite-dir", required=True, type=Path)
args = parser.parse_args()
OUT = args.suite_dir.resolve()
run = args.run_directory.resolve()
destination = run / "transition-invariants.json"
destination.unlink(missing_ok=True)
matrix = json.loads((OUT / "matrix.json").read_text())
events = [json.loads(line) for line in (run / "log.jsonl").read_text().splitlines()]
evidence = json.loads((run / "evidence.json").read_text())
assert evidence["run"]["result"]["verdict"] == "PASS", evidence["run"]["result"]
planned = next(event for event in events if event["type"] == "Planned")
test = planned["test"]
assert test in matrix, test
recorded_target = dict(planned["target"])
recorded_target["kind"] = recorded_target.pop("type")
assert recorded_target == evidence["run"]["target"], "Log and evidence target differ"
test_input = evidence["run"]["inputs"]["test"]
definition = (OUT / "test-repo/tests" / test / "test.toml").read_bytes()
assert test_input["name"] == test
assert hashlib.sha256(definition).hexdigest() == test_input["sha256"]
assert definition.decode() == test_input["toml"]
observations = [event for event in events if event["type"] == "Observed"]
checks = {check["check_id"]: check for check in evidence["checks"]}
assert len(checks) == len(evidence["checks"]) == len(observations)
assert len({entry["check_id"] for entry in observations}) == len(observations)
for observation in observations:
    check = checks[observation["check_id"]]
    for field in observation.keys() - {"type", "boot", "context", "stdout", "stderr"}:
        assert observation[field] == check[field], (observation["check_id"], field)
    for stream in ("stdout", "stderr"):
        actual = observation[stream]
        recorded = check[stream]
        artifact = (run / recorded["artifact"]["path"]).read_bytes()
        assert actual["text"].encode() == artifact
        assert actual["bytes"] == recorded["bytes"] == len(artifact)
        assert hashlib.sha256(artifact).hexdigest() == recorded["artifact"]["sha256"] == recorded["sha256"] == actual["sha256"]
        if not recorded["inline_truncated"]:
            assert actual["text"] == recorded["text"]
os_reads = [entry for entry in observations if entry.get("argv") == ["apiclient", "get", "os"]]
versions = [json.loads(entry["stdout"]["text"])["os"]["version_id"] for entry in os_reads]
assert versions == [boot[1] for boot in matrix[test]], versions
boot_reads = [entry for entry in observations if entry["plan_item"] == "boot-id"]
boot_ids = [entry["stdout"]["text"].strip() for entry in boot_reads]
assert len(boot_ids) == len(matrix[test]), boot_ids
assert len(set(boot_ids)) == len(boot_ids), boot_ids
assert all(re.fullmatch(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}", ident) for ident in boot_ids)
assert all(entry["exit_code"] == 0 for entry in [*os_reads, *boot_reads])
report = {
    "test": test,
    "run": run.name,
    "target": planned["target"],
    "log_sha256": hashlib.file_digest((run / "log.jsonl").open("rb"), "sha256").hexdigest(),
    "observed_versions": versions,
    "boot_ids": boot_ids,
    "boots": [],
    "transitions": [],
}


def observed(name):
    matches = [entry for entry in observations if entry["plan_item"] == name]
    assert len(matches) == 1, (name, len(matches))
    return matches[0]


def successful(name):
    observation = observed(name)
    assert observation["exit_code"] == 0, observation
    output = observation["stdout"]
    assert hashlib.sha256(output["text"].encode()).hexdigest() == output["sha256"], name
    assert observation["transport"]["status"] == "Success", observation
    return observation


esp = None
trust = None
bootconfig = None
for index, (boot, version, bank, transition) in enumerate(matrix[test]):
    seen = {}
    for suffix in ["command-line", "slot-uuid", "esp-hash", "firmware-trust", "persisted-bootconfig", "bank-success"]:
        seen[suffix] = successful(f"{boot}-{suffix}")["stdout"]["text"]
    uuid_line = next(line for line in seen["slot-uuid"].splitlines() if f"BOTTLEROCKET-BOOT-{bank} " in line)
    uuid = re.search(r"\b[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}\b", uuid_line).group().lower()
    args = seen["command-line"].lower()
    assert f"partuuid={uuid}/partnroff=1" in args, (boot, args, uuid)
    assert f"partuuid={uuid}/partnroff=2" in args, (boot, args, uuid)
    current_esp = seen["esp-hash"].split()[0]
    current_trust = seen["firmware-trust"].splitlines()
    current_bootconfig = seen["persisted-bootconfig"].split()[0]
    if esp is None:
        esp, trust, bootconfig = current_esp, current_trust, current_bootconfig
    assert current_esp == esp, (boot, "ESP changed")
    assert current_trust == trust, (boot, "firmware trust changed")
    assert current_bootconfig == bootconfig, (boot, "opaque bootconfig changed")
    assert re.search(rf"(?m)^Set {bank}:[^\n]*tries_left=0 successful=true$", seen["bank-success"])
    assert re.search(rf"(?m)^Active:\s+Set {bank}$", seen["bank-success"])
    report["boots"].append({
        "id": boot, "expected_version": version, "bank": bank, "boot_uuid": uuid,
        "esp_sha256": current_esp, "bootconfig_sha256": current_bootconfig,
    })
    if transition is not None:
        action = transition["action"]
        trigger_name = "reboot" if action == "reboot" else f"{action}-reboot"
        trigger = observed(f"{boot}-{trigger_name}")
        assert trigger["argv"] == ["apiclient", "reboot"], trigger
        assert trigger["started_at"] < boot_reads[index]["started_at"], trigger
        record = {
            "action": action, "from_boot_id": boot_ids[index - 1],
            "to_boot_id": boot_ids[index], "observed_version": version,
            "reboot_ssm_command": trigger["transport"]["ssm_command_id"],
            "reboot_exit_code": trigger["exit_code"],
        }
        if action == "update":
            check = successful(f"{boot}-update-check")
            assert json.loads(check["stdout"]["text"])["chosen_update"]["version"] == version
            apply = successful(f"{boot}-update-apply")
            assert apply["argv"] == ["apiclient", "update", "apply"], apply
            assert apply["ended_at"] <= trigger["started_at"]
            record["apply_ssm_command"] = apply["transport"]["ssm_command_id"]
        elif action == "rollback":
            rollback = successful(f"{boot}-rollback-flag")
            assert rollback["argv"] == ["signpost", "rollback-to-inactive"]
            record["rollback_ssm_command"] = rollback["transport"]["ssm_command_id"]
        report["transitions"].append(record)
if test in {"rust-corrupt-root", "rust-corrupt-boot"}:
    payload = json.loads((OUT / "inputs/staged-payload.json").read_text())
    assert set(payload) == {"BOOT", "ROOT", "HASH"}
    for part, artifact in payload.items():
        digest = successful(f"downgraded-staged-{part.lower()}-matches")["stdout"]["text"].split()[0]
        assert digest == artifact["raw_sha256"], (part, digest, artifact)
    staged = successful("downgraded-stage-apply")
    assert staged["argv"] == ["apiclient", "update", "apply"]
    before = successful("downgraded-corruption-before")["stdout"]["text"]
    after = successful("downgraded-corruption-after")["stdout"]["text"]
    assert before != after, "Fault injection did not change the staged partition."
    assert successful("downgraded-hash-before")["stdout"]["text"] == successful("downgraded-hash-unchanged")["stdout"]["text"]
    report["corruption"] = {
        "stage_apply_ssm_command": staged["transport"]["ssm_command_id"],
        "write_ssm_command": successful("downgraded-corrupt-slot")["transport"]["ssm_command_id"],
        "before_sha256": before.split()[0], "after_sha256": after.split()[0],
        "staged_payload": payload,
        "exhausted_slot": successful("recovered-retry-exhausted")["stdout"]["text"],
    }
report["construct_result"] = evidence["run"]["result"]
report["invariant_result"] = "PASS"
destination.write_text(json.dumps(report, indent=2) + "\n")
print(json.dumps(report, indent=2))
