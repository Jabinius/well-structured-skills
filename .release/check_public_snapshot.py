#!/usr/bin/env python3
"""Check the files selected for the public Software Engineering release."""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import re
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]
MANIFEST = Path(__file__).with_name("public-files.txt")
GENERIC_MARKERS = (
    re.compile(r"(?<!\w)/(?:Users|Volumes)/[^\s`\"']+"),
    re.compile(r"\b(?:CE|EX)-\d{8}-\d{3}\b"),
    re.compile("references/" + "经验" + "沉淀"),
    re.compile(r"https://[^\s)]+\.feishu\.cn/(?:wiki|docx)/[A-Za-z0-9]{10,}"),
)


def candidate_paths(root: Path) -> set[str]:
    result = subprocess.run(
        ["git", "-C", str(root), "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
        capture_output=True,
        check=True,
    )
    return {os.fsdecode(path) for path in result.stdout.split(b"\0") if path}


def load_private_markers(path: Path | None) -> list[re.Pattern[str]]:
    if path is None:
        return []
    markers = [line.strip() for line in path.read_text(encoding="utf-8").splitlines()
               if line.strip() and not line.lstrip().startswith("#")]
    return [re.compile(marker[3:] if marker.startswith("re:") else re.escape(marker), re.I)
            for marker in markers]


def scan_text(name: str, body: str, private_markers: list[re.Pattern[str]]) -> list[str]:
    errors: list[str] = []
    for number, line in enumerate(body.splitlines(), 1):
        if any(pattern.search(line) for pattern in GENERIC_MARKERS):
            errors.append(f"generic release marker: {name}:{number}")
        if any(marker.search(line) for marker in private_markers):
            errors.append(f"private release marker: {name}:{number}")
    return errors


def check(root: Path, private_markers: list[re.Pattern[str]]) -> list[str]:
    errors: list[str] = []
    expected = {line.strip() for line in MANIFEST.read_text(encoding="utf-8").splitlines()
                if line.strip() and not line.startswith("#")}
    actual = candidate_paths(root)
    errors.extend(f"unlisted file: {path}" for path in sorted(actual - expected))
    errors.extend(f"missing file: {path}" for path in sorted(expected - actual))

    for name in sorted(actual):
        path = root / name
        if any(marker.search(name) for marker in private_markers):
            errors.append(f"private release marker in path: {name}")
        if path.is_symlink():
            errors.append(f"symlink in release: {name}")
            continue
        if not path.is_file():
            errors.append(f"missing release file: {name}")
            continue
        try:
            body = path.read_text(encoding="utf-8")
        except UnicodeError:
            errors.append(f"non-UTF-8 release file: {name}")
            continue
        errors.extend(scan_text(name, body, private_markers))
    return errors


def check_reachable_history(root: Path, private_markers: list[re.Pattern[str]]) -> list[str]:
    errors: list[str] = []
    shallow = subprocess.check_output(
        ["git", "-C", str(root), "rev-parse", "--is-shallow-repository"], text=True
    ).strip()
    if shallow == "true":
        errors.append("release history is shallow; fetch complete history before checking")
    commits = subprocess.check_output(["git", "-C", str(root), "rev-list", "HEAD"], text=True)
    checked_blobs: set[str] = set()
    for commit in commits.splitlines():
        tree = subprocess.check_output(["git", "-C", str(root), "ls-tree", "-r", "-z", commit])
        for record in tree.split(b"\0"):
            if not record:
                continue
            metadata, path_bytes = record.split(b"\t", 1)
            _, kind, sha = metadata.decode("ascii").split()
            if kind != "blob":
                continue
            name = path_bytes.decode("utf-8")
            label = f"history {commit[:12]} {name}"
            if any(marker.search(name) for marker in private_markers):
                errors.append(f"private release marker in history path: {label}")
            if sha in checked_blobs:
                continue
            checked_blobs.add(sha)
            data = subprocess.check_output(["git", "-C", str(root), "cat-file", "blob", sha])
            try:
                body = data.decode("utf-8")
            except UnicodeError:
                errors.append(f"non-UTF-8 release history blob: {sha} {name}")
                continue
            errors.extend(scan_text(label, body, private_markers))
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT, help="public repository root")
    parser.add_argument("--private-denylist", type=Path,
                        help="local list of literal project markers, one per line")
    parser.add_argument("--require-private-denylist", action="store_true")
    parser.add_argument("--release", action="store_true",
                        help="require a clean checkout and scan every commit reachable from HEAD")
    args = parser.parse_args()
    if args.require_private_denylist and args.private_denylist is None:
        parser.error("private denylist is required for release approval")
    try:
        private_markers = load_private_markers(args.private_denylist)
        if args.require_private_denylist and not private_markers:
            parser.error("private denylist must contain at least one marker")
        errors = check(args.root.resolve(), private_markers)
        if args.release:
            status = subprocess.check_output(
                ["git", "-C", str(args.root.resolve()), "status", "--porcelain", "--untracked-files=all"],
                text=True,
            )
            if status:
                errors.append("release checkout has uncommitted or untracked files")
            errors.extend(check_reachable_history(args.root.resolve(), private_markers))
    except (OSError, subprocess.CalledProcessError) as exc:
        print(f"release check failed to run: {exc}", file=sys.stderr)
        return 2
    for error in errors:
        print(error, file=sys.stderr)
    if errors:
        return 1
    print(f"public snapshot check passed: {len(candidate_paths(args.root.resolve()))} files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
