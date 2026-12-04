#!/usr/bin/env python3
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

parser = argparse.ArgumentParser()
parser.add_argument("archive_directory", type=Path)
parser.add_argument("output", type=Path)
args = parser.parse_args()
manifest = {}
for part, suffix in {"BOOT": "-boot.ext4.lz4", "ROOT": "-root.ext4.lz4", "HASH": "-root.verity.lz4"}.items():
    candidates = [
        path for path in args.archive_directory.glob("*" + suffix)
        if path.is_file() and not path.is_symlink()
    ]
    if len(candidates) != 1:
        parser.error(f"Expected exactly one real {suffix} archive.")
    source = candidates[0]
    raw_hash = hashlib.sha256()
    size = 0
    prefix = bytearray()
    process = subprocess.Popen(["lz4", "-d", "-c", str(source)], stdout=subprocess.PIPE)
    while chunk := process.stdout.read(1024 * 1024):
        if len(prefix) < 4096:
            prefix.extend(chunk[:4096 - len(prefix)])
        size += len(chunk)
        raw_hash.update(chunk)
    process.stdout.close()
    if process.wait() != 0:
        raise SystemExit(f"Cannot decompress {source.name}.")
    manifest[part] = {
        "archive": source.name,
        "archive_sha256": hashlib.file_digest(source.open("rb"), "sha256").hexdigest(),
        "raw_bytes": size,
        "raw_sha256": raw_hash.hexdigest(),
    }
    if part in {"BOOT", "ROOT"}:
        if prefix[1024:1028] == bytes.fromhex("e2 e1 f5 e0"):
            filesystem, offset, before, replacement = "erofs", 1024, "e2 e1 f5 e0", b"b"
        elif prefix[1080:1082] == bytes.fromhex("53 ef"):
            filesystem, offset, before, replacement = "ext4", 1080, "53 ef", b"R"
        else:
            raise SystemExit(f"Cannot identify the {part} filesystem magic.")
        original = bytes.fromhex(before)
        changed_bits = original[0] ^ replacement[0]
        assert changed_bits != 0 and changed_bits & (changed_bits - 1) == 0
        after = replacement + original[1:]
        manifest[part]["filesystem"] = filesystem
        manifest[part]["fault"] = {
            "offset": offset, "before": before, "after": after.hex(" "),
            "stdin": replacement.decode("ascii"),
        }
args.output.write_text(json.dumps(manifest, indent=2) + "\n")
