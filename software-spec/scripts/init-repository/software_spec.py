"""Software Spec 客户端。只发往核实的本机入口，项目配置只包含项目 UUID。"""
import argparse
import base64
import getpass
import hashlib
import subprocess
import json
import os
from pathlib import Path
import re
import socket
import stat
import sys
import tempfile
import unicodedata
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener
from uuid import UUID

ORIGIN = "http://software-spec.test:4317"
MARKER = ".agents/software-spec.json"
LOCAL = Path.home() / ".config/software-engineering/keys"
READ = ("status", "schema", "templates", "kinds", "capabilities", "documents", "objects", "relations",
        "impact", "checks", "comments", "versions", "reviews", "events", "sources", "search", "simulate",
        "tree", "workflow", "board", "repositories", "system", "views", "designs", "changes", "source", "lint", "preferences", "semantic", "ideas")
WRITE = ("preview", "document", "object", "batch", "comment", "reply", "submit", "snapshot", "design", "artwork", "code", "save-source", "judge", "idea")


class StopRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def binding(path):
    """标记缺损或链接异常也保持写保护。"""
    for base in [path, *path.parents]:
        marker = base / MARKER
        if marker.is_symlink() or marker.exists():
            return marker
    return None


def protect_local(path):
    marker = binding(Path(path).absolute()) or binding(Path(path).resolve())
    if marker:
        raise ValueError("项目已有 Software Spec 标记。请在对应项目根目录使用 program.py spec . status 核对项目，禁止重建或恢复本地文档写入。")


def start_project(root, title, description):
    """在本机登记临时请求。确认链接只允许本人在应用里建项。"""
    project = Path(root).resolve(strict=True)
    protect_local(project)
    if not project.is_dir():
        raise ValueError("请指定项目目录")
    return initialize(project, title, description)["url"]


def transport():
    addresses = {s[4][0] for s in socket.getaddrinfo("software-spec.test", 4317, type=socket.SOCK_STREAM)}
    if addresses != {"127.0.0.1"}:
        raise ValueError("请确认 software-spec.test 只解析到 127.0.0.1")
    return build_opener(StopRedirect(), ProxyHandler({}))


def charter_proposal(draft, revision):
    """只接受绑定本次提交的项目立项草稿，接入范围和测试清单不进入立项书。"""
    if not isinstance(draft, dict) or set(draft) != {"revision", "charter"} or draft["revision"] != revision:
        raise ValueError("立项草稿与当前 Git 提交不一致，请重新核对版本")
    charter = draft["charter"]
    keys = {"why", "users", "outcome", "tradeoffs", "architecture", "success"}
    if not isinstance(charter, dict) or set(charter) != keys or not all(
            isinstance(v, str) and 0 < len(v.strip()) <= 8000 for v in charter.values()):
        raise ValueError("立项草稿请分别填写 why、users、outcome、tradeoffs、architecture、success")
    return {"revision": revision, "charter": {k: v.strip() for k, v in charter.items()}}


def initialize(root, title=None, description="", history=False, git=False, join=None, draft=None):
    """只登记待确认的初始化请求。本人在网页确认后，凭据仍需单独签发。"""
    project = Path(root).resolve(strict=True)
    protect_local(project)
    if not project.is_dir() or not project.name or (project / ".agents").is_symlink():
        raise ValueError("请使用实际项目根目录，配置目录不能是符号链接")
    if str(project).startswith("/Volumes/") and not Path(*project.parts[:3]).is_mount():
        raise ValueError("目标数据盘离线，已停止初始化")
    if draft is not None and (not git or join is not None):
        raise ValueError("立项草稿仅用于从 Git 提交初始化新项目")
    if join is not None:
        join = checked_uuid(join)
    # Presence of the historical manifest suggests a guide. Never read or modify its contents.
    legacy = project / 'docs'
    if not legacy.is_symlink() and not (legacy / 'manifest.json').is_symlink():
        history = history or (legacy / 'manifest.json').is_file()
    body = {"directory": str(project), "name": title or project.name, "description": description,
            "historyGuide": history}
    if git:
        tree, package_name, summary = git_baseline(project)
        if draft is not None:
            body["charterDraft"] = charter_proposal(draft, tree["revision"])
        body.update(git=tree, name=title or package_name or project.name, description=description or summary)
    head = checkout(project, tree["revision"] if git else None)
    if head:
        body["head"] = head
    raw = json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode()
    if len(raw) > 8 * 1024 * 1024:
        raise ValueError("当前提交的文件清单超过 8 MiB，请改用普通初始化")
    req = Request(ORIGIN + "/api/v1/initializations", data=raw,
                  headers={"Origin": ORIGIN, "X-Spec-Request": "1", "Content-Type": "application/json"})
    try:
        with transport().open(req, timeout=10) as response:
            result = json.load(response)
    except HTTPError as exc:
        raise ValueError("初始化请求未登记，HTTP %s。请核对项目目录、名称和本机应用版本" % exc.code) from None
    except OSError:
        raise ValueError("无法连接 Software Spec。请先启动 " + ORIGIN) from None
    uid = checked_uuid(result["id"])
    return {"url": ORIGIN + "/#/new?request=" + uid + ("&join=" + join if join else ""),
            "expiresAt": result["expiresAt"], **({"head": head} if head else {}),
            **({"git": {k: v for k, v in tree.items() if k != "files"}, "fileCount": len(tree["files"])} if git else {}),
            "next": "打开本机链接，选择新建项目或加入项目。确认目录、项目与版本后，在 Agent Key 页核对绑定命令。"}


def checked_uuid(value):
    parsed = str(UUID(value))
    if parsed != value:
        raise ValueError("请使用完整的小写 UUID")
    return parsed


def safe_key(key):
    if not re.fullmatch(r"ss_[0-9A-Za-z_-]{43}", key):
        raise ValueError("需要本项目的 Agent Key。请使用 bind 交互输入，或设置 SOFTWARE_SPEC_AGENT_KEY")
    return key


def read_key(project):
    env = os.getenv("SOFTWARE_SPEC_AGENT_KEY")
    if env:
        return safe_key(env)
    file = LOCAL / project
    if not file.exists():
        raise ValueError("找不到本项目的 Agent Key，请重新绑定")
    with os.fdopen(os.open(file, os.O_RDONLY | os.O_NOFOLLOW), encoding="utf8") as f:
        info = os.fstat(f.fileno())
        if info.st_uid != os.getuid() or not stat.S_ISREG(info.st_mode) or info.st_mode & 0o077:
            raise ValueError("密钥文件须仅本人可读写")
        return safe_key(f.read().strip())


def save(path, value):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    if path.parent.is_symlink() or path.is_symlink():
        raise ValueError("拒绝向符号链接保存配置")
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False, encoding="utf8") as f:
        tmp = Path(f.name)
        f.write(value)
    try:
        tmp.chmod(0o600)
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


class Client:
    def __init__(self, project, key):
        self.project = checked_uuid(project)
        self.key = safe_key(key)
        self.op = transport()
        session = self.request("session")
        if (session.get("actor") or {}).get("type") != "agent" or session.get("projectId") != self.project:
            raise ValueError("身份或项目不匹配，停止操作。请在目标目录核对项目编号和 Agent Key 所属项目，重新复制绑定命令。")
        self.session = session

    def request(self, path, method="GET", data=None):
        req = Request(ORIGIN + "/api/v1/" + path, method=method,
                      data=None if data is None else json.dumps(data, ensure_ascii=False).encode(),
                      headers={"Authorization": "Bearer " + self.key, "Content-Type": "application/json"})
        try:
            with self.op.open(req, timeout=100 if method == "POST" and path.endswith("/semantic") else 20) as response:
                return json.load(response)
        except HTTPError as exc:
            try:
                detail = json.load(exc)["error"]
                message = " ".join(str(detail[k]) for k in ("ruleId", "code", "path", "message") if detail.get(k))
            except (TypeError, KeyError, ValueError, AttributeError):
                message = "请核对应用与账号状态"
            if exc.code in (401, 403):
                message += "。请在 Agent Key 页核对所属项目、权限和有效期，必要时重新签发并绑定。"
            raise ValueError("HTTP %s %s" % (exc.code, message)) from None
        except OSError:
            raise ValueError("无法连接本机应用。请确认服务已启动且 software-spec.test 指向 127.0.0.1，再在目标目录运行 status。") from None

    def confirm_binding(self):
        """只在核对项目并读取或写入本机标记后，登记本密钥最近的验证时间。"""
        if not self.session.get("bindingReceipt"):
            return {}
        try:
            result = self.scoped("connection", "POST", {"verified": True})
            return {"verifiedAt": result["checked"]}
        except (OSError, KeyError, ValueError):
            return {"warning": "本机已绑定，应用未收到验证时间。请在项目根目录重新运行 status。"}

    def scoped(self, suffix="", method="GET", data=None):
        return self.request("projects/" + self.project + ("/" + suffix if suffix else ""), method, data)


def parse_body():
    if sys.stdin.isatty():
        raise ValueError("请通过标准输入传递 JSON 对象")
    data = json.load(sys.stdin)
    if not isinstance(data, dict):
        raise ValueError("输入须为 JSON 对象")
    return data


def item_id(value):
    if not value or not re.fullmatch(r"[A-Z0-9]{1,12}-[0-9]{3,10}", value):
        raise ValueError("请提供对象或文档编号")
    return value


def image_payload(root, path):
    """只读取明确指定的项目内画框图片。禁止跟随链接或读取设备。"""
    if not path or path.is_absolute() or ".." in path.parts or not path.name:
        raise ValueError("请用 --file 指定项目内导出图的相对路径")
    mime = {".png": "png", ".jpg": "jpeg", ".jpeg": "jpeg", ".webp": "webp"}.get(path.suffix.lower())
    if not mime:
        raise ValueError("支持 PNG、JPEG 或 WebP 静态图")
    file = root / path
    if file.resolve(strict=True) != file or not file.is_file():
        raise ValueError("请选择项目内的常规文件，不跟随符号链接")
    with os.fdopen(os.open(file, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)), "rb") as stream:
        meta = os.fstat(stream.fileno())
        if not stat.S_ISREG(meta.st_mode) or meta.st_size > 5 * 1024 * 1024:
            raise ValueError("请选择 5 MiB 以内的常规图像文件")
        raw = stream.read(5 * 1024 * 1024 + 1)
    if len(raw) != meta.st_size or not raw:
        raise ValueError("图像为空或读取期间发生变化")
    return "data:image/" + mime + ";base64," + base64.b64encode(raw).decode("ascii")


def code_input(root, path):
    """Return only the version and relative file identifiers. Source stays in the original project."""
    if path is not None:
        if (path.is_absolute() or ".." in path.parts or not path.name or
                any(k.lower() == ".git" for k in path.parts)):
            raise ValueError("请指定当前项目中的脚本相对路径")
        file = root / path
        if file.resolve(strict=True) != file or not file.is_file():
            raise ValueError("只允许项目内的常规文件，请勿使用链接")
        digest = hashlib.sha256()
        with os.fdopen(os.open(file, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)), "rb") as source:
            before = os.fstat(source.fileno())
            if not stat.S_ISREG(before.st_mode):
                raise ValueError("请选择常规文件")
            for chunk in iter(lambda: source.read(128 * 1024), b""):
                digest.update(chunk)
            after = os.fstat(source.fileno())
        if (not os.path.samestat(after, file.lstat()) or
                (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns)):
            raise ValueError("脚本正在修改，请保存后重试")
        return {"type": "file", "revision": digest.hexdigest(), "files": [
            {"path": path.as_posix(), "digest": digest.hexdigest(), "mode": "file"}]}

    return {"type": "git", **git_tree(root, clean=True)}


def git_read(root, *parts):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("GIT_", "SOFTWARE_SPEC_"))}
    env.update(GIT_OPTIONAL_LOCKS="0", GIT_NO_LAZY_FETCH="1", GIT_TERMINAL_PROMPT="0",
               GIT_ALLOW_PROTOCOL="", GIT_CONFIG_NOSYSTEM="1", GIT_PAGER="cat")
    try:
        return subprocess.check_output(
            ["git", "--no-replace-objects", "-c", "core.fsmonitor=false", *parts],
            cwd=root, env=env, stderr=subprocess.PIPE, timeout=45)
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired, OSError):
        raise ValueError("请在已有提交的 Git 仓库根目录执行。新项目去掉 --git，独立脚本可用 code --file 指定。") from None


def git_head(root):
    return git_read(root, "rev-parse", "--verify", "HEAD^{commit}").strip().decode("ascii")


def checkout(root, expected=None):
    """Capture the checkout only. No remote URL, network request or branch change."""
    dot = root / ".git"
    if not dot.exists() or dot.is_symlink():
        if expected:
            raise ValueError("Git 目录发生变化，请重新核对")
        return None

    def branch():
        try:
            ref = git_read(root, "symbolic-ref", "--quiet", "HEAD").decode("utf8").strip()
            return ref.removeprefix("refs/heads/")
        except ValueError:
            return None

    name = branch()
    try:
        revision = git_head(root)
    except ValueError:
        if expected:
            raise
        return {"branch": name} if name else None
    if (expected and expected != revision) or name != branch():
        raise ValueError("Git 分支或提交已变化，请重新核对")
    return {"branch": name, "revision": revision}


def git_tree(root, clean):
    top = git_read(root, "rev-parse", "--show-toplevel").removesuffix(b"\n")
    if Path(os.fsdecode(top)).resolve() != root:
        raise ValueError("当前项目不是此 Git 仓库的根目录，停止登记")
    revision = git_head(root)
    listing = git_read(root, "ls-tree", "-r", "-z", "--full-tree", revision)
    items = []
    for row in listing.split(b"\0"):
        if not row:
            continue
        if len(items) >= 50000:
            raise ValueError("当前提交超过 50,000 个文件，请改用普通初始化")
        meta, filename = row.split(b"\t", 1)
        mode, _, digest = meta.decode("ascii").split()
        try:
            name = filename.decode("utf-8")
        except UnicodeDecodeError:
            raise ValueError("Git 提交中含非 UTF-8 路径，请改用普通初始化") from None
        items.append({"path": name, "digest": digest, "mode": mode})
    if clean:
        status = git_read(root, "status", "--porcelain=v1", "-z", "--untracked-files=all", "--ignore-submodules=none")
        if any(row and row != b"?? " + MARKER.encode() for row in status.split(b"\0")):
            raise ValueError("存在尚未提交的改动或新文件。请先核对工作区，当前操作不会提交代码。")
    if git_head(root) != revision:
        raise ValueError("代码版本已变化，请重新核对")
    if not items:
        raise ValueError("当前提交没有文件")
    return {"revision": revision, "files": items}


VERSION = re.compile(r"(?:0|[1-9]\d{0,5})(?:\.(?:0|[1-9]\d{0,5})){2}", re.ASCII)


def declared_fields(manifest, raw):
    """Read literal root metadata only. Do not evaluate scripts, includes or dynamic fields."""
    if manifest == "package.json":
        return json.loads(raw)
    section = "package" if manifest == "Cargo.toml" else "project"
    if sys.version_info >= (3, 11):
        import tomllib
        return tomllib.loads(raw).get(section, {})
    # Python 3.9/3.10 recognize only literal single-line values in an exact table.
    selected, data = False, {}
    for line in raw.splitlines():
        if line.lstrip().startswith("["):
            selected = line.strip() == "[" + section + "]"
        elif selected:
            match = re.fullmatch(r"""\s*(name|description|version)\s*=\s*(["'])([^'"\\]*)\2\s*""", line)
            if match:
                data[match.group(1)] = match.group(3)
    return data


def visible_field(value, limit):
    if not isinstance(value, str):
        return ""
    value = value.strip()
    if len(value) > limit or re.search(
            r"[\x00-\x1f\x7f<>\u202a-\u202e\u2066-\u2069]|://|[\w.+-]+@[\w.-]+|(?:password|token|secret|api[-_ ]?key|密钥|密码)\s*[:=]|[A-Za-z0-9_-]{36,}",
            value, re.IGNORECASE):
        return ""
    return value


def git_baseline(root):
    tree = git_tree(root, clean=False)
    by_path = {item["path"]: item["digest"] for item in tree["files"] if item["mode"].startswith("100")}
    name, description = "", ""
    for manifest in ("package.json", "pyproject.toml", "Cargo.toml"):
        oid = by_path.get(manifest)
        if not oid:
            continue
        try:
            if int(git_read(root, "cat-file", "-s", oid)) > 256 * 1024:
                continue
            data = declared_fields(manifest, git_read(root, "cat-file", "blob", oid).decode("utf8"))
        except (ValueError, RecursionError):
            continue
        if not isinstance(data, dict):
            continue
        name = name or visible_field(data.get("name"), 120)
        description = description or visible_field(data.get("description"), 600)
        version = visible_field(data.get("version"), 20)
        if VERSION.fullmatch(version):
            tree.update(version=version, source="manifest", manifest=manifest)
            break
    tags = git_read(root, "tag", "--points-at", tree["revision"], "--format=%(refname:strip=2)")
    matches = [tag.removeprefix("v") for tag in tags.decode("utf-8", "replace").splitlines()]
    versions = [v for v in matches if VERSION.fullmatch(v)]
    if versions:
        tree.pop("manifest", None)
        tree.update(version=max(versions, key=lambda v: tuple(map(int, v.split(".")))), source="tag")
    elif "version" not in tree:
        tree.update(version="0.1.0", source="default")
    if git_head(root) != tree["revision"]:
        raise ValueError("准备立项期间 HEAD 发生变化，请重新运行")
    return tree, name, description


def run(args):
    root = args.root.resolve(strict=True)
    marker = root / MARKER
    outer = binding(root.parent)
    if outer and not marker.exists():
        raise ValueError("上级目录已有 Software Spec 标记，请在对应项目根目录操作")
    if marker.parent.is_symlink() or marker.is_symlink():
        raise ValueError("项目配置禁止使用符号链接")
    config = json.loads(marker.read_text(encoding="utf8")) if marker.exists() else {}
    if config.get("mode") == "official":
        raise ValueError("本项目使用独立手册。按 .agents/software-spec.json 中的 documentation 和 userDocumentation 分别维护内部设计和用户文档，禁止使用自身实例写入")
    action, target = args.action, args.target
    if args.file and action not in ("artwork", "code"):
        raise ValueError("--file 只用于保存界面设计图或登记独立脚本")
    if args.release and action != "capabilities":
        raise ValueError("--release 仅用于指定设计能力对应的技术版本")
    if args.join is not None and action != "init":
        raise ValueError("--join 仅用于初始化时预选要加入的项目")
    if args.git and action != "init":
        raise ValueError("--git 仅用于从 Git 提交初始化项目")
    if args.charter_stdin and (action != "init" or not args.git or args.join is not None):
        raise ValueError("--charter-stdin 仅用于新项目的 init --git")
    if args.history and action != "init":
        raise ValueError("--history 仅用于初始化时显示接入引导")
    if action == "init":
        if target:
            raise ValueError("请用 --name 指定项目名称")
        draft = parse_body() if args.charter_stdin else None
        return initialize(root, args.name, args.description, args.history, args.git, args.join, draft)
    if action == "bind":
        project = checked_uuid(target or "")
        if marker.exists() and config != {"projectId": project}:
            raise ValueError("存在其他项目配置，停止绑定")
        if not args.root.is_dir():
            raise ValueError("请指定仓库目录")
        key = os.getenv("SOFTWARE_SPEC_AGENT_KEY")
        if not key:
            if not sys.stdin.isatty():
                raise ValueError("非交互环境请通过 SOFTWARE_SPEC_AGENT_KEY 提供密钥")
            key = getpass.getpass("Agent Key（输入隐藏） ")
        client = Client(project, key)
        state = client.scoped()
        if state["id"] != project:
            raise ValueError("项目身份核对失败")
        if not os.getenv("SOFTWARE_SPEC_AGENT_KEY") or args.store_key:
            save(LOCAL / project, key + "\n")
        save(marker, json.dumps({"projectId": project}, indent=2) + "\n")
        return {"bound": project, "name": state["name"], "scopes": client.session["scopes"], **client.confirm_binding()}
    if not config.get("projectId"):
        raise ValueError("当前目录未绑定。请进入项目根目录，从应用的 Agent Key 页复制对应项目的绑定命令。")
    project = checked_uuid(config["projectId"])
    client = Client(project, read_key(project))
    if action == "capabilities":
        if target and not re.fullmatch("[a-z][a-z0-9-]{0,63}", target):
            raise ValueError("设计类型标识无效")
        if args.version or (args.release and not target):
            raise ValueError("请用 capabilities 类型标识 --release 技术版本 查询版本对应的表单")
        query = urlencode({k: v for k, v in (("kind", args.kind), ("release", args.release)) if v})
        return client.request("capabilities" + ("/" + target if target else "") + ("?" + query if query else ""))
    if action in ("schema", "kinds", "templates"):
        if target and not re.fullmatch("[a-z][a-z0-9-]{0,63}", target):
            raise ValueError("模板或类型标识有误")
        return client.request(action + ("/" + target if target else ""))
    if args.version and action in WRITE:
        raise ValueError("历史版本只读")
    query = {k: v for k, v in vars(args).items() if k in ("version", "kind", "template", "status", "author", "before", "subject") and v}
    suffix = "?" + urlencode(query) if query else ""
    if action == "ideas":
        if target:
            query["target"] = item_id(target)
        return client.scoped("ideas" + ("?" + urlencode(query) if query else ""))
    if action == "idea":
        if target:
            raise ValueError("请从标准输入传入带 action 和 expectedAt 的构思记录")
        data = parse_body()
        if data.get("action") not in ("note", "question", "propose", "comment", "research", "evidence") or "existing" in data:
            raise ValueError("Agent 可记录想法、提出问题和方案、讨论、调研或提交证据。关联已有讨论、决定与定版请由本人操作。")
        if not data.get("expectedAt"):
            raise ValueError("请先用 ideas 核对构思，传入这次读取的 expectedAt")
        return client.scoped("ideas", "POST", data)
    if action == "source":
        if target not in (None, "idl", "json"):
            raise ValueError("导出格式为 idl 或 json")
        query["language"] = target or "idl"
        return client.scoped("source?" + urlencode(query))
    if action == "judge":
        if target:
            raise ValueError("从标准输入传入对象，keys 指定已核对的片段")
        selection = parse_body()
        if set(selection) != {"keys"}:
            raise ValueError("Agent 只能提交 keys，不能覆盖缓存结果")
        return client.scoped("semantic", "POST", selection)
    if action in ("lint", "save-source"):
        if target:
            raise ValueError("从标准输入传入包含 language 和 text 的 JSON 对象")
        return client.scoped("source" if action == "save-source" else "lint" + suffix, "POST", parse_body())
    if action == "code":
        if target:
            raise ValueError("登记代码不接受条目编号。独立脚本请使用 --file")
        state = client.scoped("workflow")
        if not state["version"]:
            raise ValueError("请先创建目标版本")
        values = code_input(root, args.file)
        # Match the folder selected by the owner without sending the absolute path.
        values["location"] = hashlib.sha256(unicodedata.normalize("NFC", str(root)).encode()).hexdigest()
        if values["type"] == "git":
            values["branch"] = checkout(root, values["revision"])["branch"]
        return client.scoped("code", "POST", {**values, "expectedAt": state["updatedAt"]})
    if action == "status":
        state = client.scoped(suffix)
        if state.get("id") != project:
            raise ValueError("核对项目编号失败。请确认当前项目目录和密钥，再运行 status。")
        return {**client.confirm_binding(), **{k: state[k] for k in ("id", "name", "version", "phase", "updatedAt", "archived", "checks")},
                "guided": "flow" in state,
                "actor": client.session["actor"], "scopes": client.session["scopes"],
                "url": ORIGIN + "/#/p/" + project + ("?"+urlencode({"version": args.version}) if args.version else ""), "documents": len(state["documents"]), "objects": len(state["objects"])}
    if action in ("views", "designs"):
        return client.scoped(action + "/" + item_id(target) + suffix)
    if action == "impact":
        key = item_id(target)
        return client.scoped(("documents/" if key.startswith("DOC-") else "objects/") + key + "/impact" + suffix)
    if action == "simulate":
        return client.scoped("objects/" + item_id(target) + "/simulate" + suffix, "POST", parse_body())
    if action == "search":
        if not target:
            raise ValueError("需要检索词")
        state = client.scoped(suffix)
        def matches(rows):
            return [x for x in rows if target.casefold() in json.dumps(x, ensure_ascii=False).casefold()]

        hits = {k: matches(state[k]) for k in ("documents", "objects", "threads")}
        if state.get("ideas"):
            hits["ideas"] = {name: matches(rows) for name, rows in state["ideas"].items() if isinstance(rows, list)}
        return hits
    if action == "comments" and target and not re.fullmatch("[a-f0-9-]{36}", target):
        query["target"] = item_id(target)
        return client.scoped("comments?" + urlencode(query))
    if action in READ:
        route = action
        if target:
            if action in ("documents", "objects"):
                route += "/" + item_id(target)
            elif action in ("sources", "comments"):
                route += "/" + checked_uuid(target)
            elif action == "events" and target.isdecimal():
                route += "/" + target
            else:
                raise ValueError("本查询无需目标编号")
        return client.scoped(route + suffix)
    if action == "artwork":
        route = "objects/" + item_id(target)
        current = client.scoped(route)
        if current["kind"] not in ("screen", "component"):
            raise ValueError("导出图只适用于界面或界面组件")
        data = {"expectedAt": current["updated"]["at"], "attributes": {"artwork": image_payload(root, args.file)}}
        result = client.scoped(route, "PATCH", data)
        return {"id": result["id"], "title": result["title"], "artwork": result["attributes"]["artwork"]}
    body = parse_body()
    if action in ("document", "object"):
        route = action + "s"
        if target:
            return client.scoped(route + "/" + item_id(target), "PATCH", body)
        return client.scoped(route, "POST", body)
    if action == "reply":
        return client.scoped("comments/" + checked_uuid(target or "") + "/reply", "POST", body)
    if action == "preview":
        result = client.scoped("preview", "POST", {"document": body, **({"id": item_id(target)} if target else {})})
        if result.get("previewPath"):
            result["previewUrl"] = ORIGIN + result["previewPath"]
        return result
    if action == "submit":
        return client.scoped("reviews", "POST", {**body, "action": "submit"})
    if action == "snapshot":
        return client.scoped("workflow", "POST", {**body, "action": "snapshot"})
    if action == "design":
        return client.scoped("designs" + ("/" + item_id(target) if target else ""),
                             "PATCH" if target else "POST", body)
    if action == "batch":
        return client.scoped("batch", "POST", body)
    if action == "comment":
        return client.scoped("comments", "POST", body)
    raise ValueError("不支持的操作")


def main(argv=None):
    parser = argparse.ArgumentParser(prog="program.py spec", description=__doc__, allow_abbrev=False)
    parser.add_argument("root", type=Path)
    parser.add_argument("action", choices=("init", "bind", *READ, *WRITE))
    parser.add_argument("target", nargs="?")
    parser.add_argument("--name", help="初始化时的项目名称，默认使用目录名")
    parser.add_argument("--description", default="", help="初始化时的项目简介")
    parser.add_argument("--join", metavar="PROJECT_UUID", help="预选要加入的项目，仍需本人在网页确认")
    parser.add_argument("--git", action="store_true", help="仅从本机 Git 当前提交起草立项书和目标版本，忽略未提交的修改")
    parser.add_argument("--charter-stdin", action="store_true", help="从标准输入接收与 Git 提交绑定的立项草稿 JSON，由本人核对后确认")
    parser.add_argument("--history", action="store_true", help="在初始化确认页预选历史资料接入引导，不读取文件")
    parser.add_argument("--file", type=Path, help="项目内设计导出图或独立脚本的相对路径")
    parser.add_argument("--version")
    parser.add_argument("--release", help="设计使用的技术版本，如 PostgreSQL 18 的 18")
    parser.add_argument("--kind")
    parser.add_argument("--template")
    parser.add_argument("--status", choices=("open", "resolved"))
    parser.add_argument("--author", choices=("owner", "agent"))
    parser.add_argument("--subject")
    parser.add_argument("--before", type=int)
    parser.add_argument("--store-key", action="store_true", help="绑定时将环境中的密钥保存到仓库外的个人配置目录")
    try:
        print(json.dumps(run(parser.parse_args(argv)), ensure_ascii=False, indent=2))
    except (OSError, KeyError, ValueError, AttributeError, TypeError) as exc:
        raise SystemExit("Software Spec 操作停止，" + str(exc)) from None


if __name__ == "__main__":
    main()
