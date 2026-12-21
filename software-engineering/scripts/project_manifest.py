"""Register an existing project library or validate its identity. No external I/O."""
from __future__ import annotations

import argparse
import json
import re
import uuid
from pathlib import Path

KIND = "software-engineering.project"
DEFAULTS = {"index": "0-索引.md", "introduction": "A-立项/A1-项目介绍.md"}
SCHEMA = Path(__file__).with_name("project-manifest.schema.json")
if not SCHEMA.is_file():
    SCHEMA = Path(__file__).resolve().parents[4] / "schemas" / SCHEMA.name


def check_value(value, spec, field="manifest"):
    """The JSON Schema subset used by the CLI and the Web scanner."""
    types = {"object": dict, "string": str, "integer": int, "array": list}
    if "type" in spec and type(value) is not types[spec["type"]]:
        raise ValueError(f"{field} 类型错误")
    if ("const" in spec and value != spec["const"]) or ("enum" in spec and value not in spec["enum"]):
        raise ValueError(f"{field} 取值或版本不支持")
    if "pattern" in spec and not re.search(spec["pattern"], value):
        raise ValueError(f"{field} 内容或格式不符合约定")
    if "maxLength" in spec and len(value) > spec["maxLength"]:
        raise ValueError(f"{field} 太长")
    if isinstance(value, list):
        for i, child in enumerate(value):
            check_value(child, spec["items"], f"{field}[{i}]")
        if spec.get("uniqueItems") and len(set(value)) != len(value):
            raise ValueError(f"{field} 含重复值")
    if isinstance(value, dict):
        for key in spec.get("required", []):
            if key not in value:
                raise ValueError(f"{field} 缺少 {key}")
        for key, child in value.items():
            if key not in spec["properties"]:
                raise ValueError(f"{field} 不支持 {key}")
            check_value(child, spec["properties"][key], f"{field}.{key}")


def validate(root: Path, data: dict):
    check_value(data, json.loads(SCHEMA.read_text(encoding="utf8")))
    for key, default in DEFAULTS.items():
        rel = data.get("documentation", {}).get(key, default)
        target = root / rel
        if not target.resolve().is_relative_to(root.resolve()) or target.is_symlink() or not target.is_file():
            raise ValueError(f"documentation.{key} 指向库外或文件缺失 {rel}")
    return data


def read(root: Path):
    path = root / "manifest.json"
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 65536:
        raise ValueError("需要文档根目录中的常规 manifest.json 文件，最大 64 KiB")
    return validate(root, json.loads(path.read_text(encoding="utf8")))


def register(root: Path, **metadata):
    data = validate(root, dict(metadata, kind=KIND, schemaVersion=1, id=str(uuid.uuid4())))
    with (root / "manifest.json").open("x", encoding="utf8") as out:
        json.dump(data, out, ensure_ascii=False, indent=2)
        out.write("\n")
    return data


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path)
    cli.add_argument("--init", action="store_true")
    cli.add_argument("--name")
    cli.add_argument("--display-name")
    cli.add_argument("--description")
    args = cli.parse_args()
    try:
        project = (register(args.root, name=args.name, displayName=args.display_name, description=args.description)
                   if args.init else read(args.root))
        print(project["displayName"], project["id"])
    except (OSError, ValueError) as e:
        cli.error(str(e))
