# -*- coding: utf-8 -*-

# @Author  : wzdnzd
# @Time    : 2022-07-15

import contextlib
import hashlib
import http.server
import os
import re
import tempfile
import threading
import time
import urllib.parse
import urllib.request
from pathlib import Path
from threading import Lock

try:
    import fcntl
except ImportError:
    fcntl = None

try:
    import msvcrt
except ImportError:
    msvcrt = None

import binaries
import utils
from config.models import CONVERT_TARGETS, normalize_target
from logger import logger

PATH = os.path.abspath(os.path.dirname(os.path.dirname(__file__)))

FILE_LOCK = Lock()
LOCK_TIMEOUT = 30.0
LOCK_POLL_INTERVAL = 0.05
SECTION_HEADER = re.compile(r"^\s*\[([^\[\]\r\n]+)\]\s*$")
URL_SCHEME = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*://")


def _section_key(name: str) -> str:
    value = utils.trim(name)
    if value.startswith("[") and value.endswith("]"):
        value = value[1:-1].strip()
    return value.casefold()


def _parse_sections(content: str) -> tuple[list[str], dict[str, list[str]]]:
    text = content.replace("\r\n", "\n").replace("\r", "\n")
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines.pop()

    preamble: list[str] = []
    sections: dict[str, list[str]] = {}
    current_key: str | None = None
    current_lines: list[str] = []

    def commit() -> None:
        nonlocal current_lines
        if current_key is None:
            return
        while current_lines and not current_lines[-1].strip():
            current_lines.pop()
        sections.pop(current_key, None)
        sections[current_key] = current_lines
        current_lines = []

    for line in lines:
        matched = SECTION_HEADER.match(line)
        if matched:
            commit()
            section_name = matched.group(1).strip()
            current_key = section_name.casefold()
            current_lines = [f"[{section_name}]"]
        elif current_key is None:
            preamble.append(line)
        else:
            current_lines.append(line)

    commit()

    while preamble and not preamble[-1].strip():
        preamble.pop()
    while preamble and not preamble[0].strip():
        preamble.pop(0)
    return preamble, sections


def _render_sections(preamble: list[str], sections: dict[str, list[str]]) -> str:
    blocks: list[str] = []
    if any(line.strip() for line in preamble):
        blocks.append("\n".join(preamble))
    for lines in sections.values():
        while lines and not lines[0].strip():
            lines.pop(0)
        while lines and not lines[-1].strip():
            lines.pop()
        if lines:
            blocks.append("\n".join(lines))
    return "\n\n".join(blocks) + ("\n" if blocks else "")


@contextlib.contextmanager
def _file_lock(filepath: str):
    key = hashlib.sha256(
        os.path.normcase(os.path.abspath(filepath)).encode("utf-8")
    ).hexdigest()[:24]
    lock_path = os.path.join(tempfile.gettempdir(), f"aggregator-subconverter-{key}.lock")

    if not FILE_LOCK.acquire(timeout=LOCK_TIMEOUT):
        raise TimeoutError(f"timed out waiting for process lock: {filepath}")

    handle = None
    locked = False
    try:
        handle = open(lock_path, "a+b")
        handle.seek(0, os.SEEK_END)
        if handle.tell() == 0:
            handle.write(b"\0")
            handle.flush()

        deadline = time.monotonic() + LOCK_TIMEOUT
        while True:
            try:
                handle.seek(0)
                if os.name == "nt":
                    msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                locked = True
                break
            except OSError:
                if time.monotonic() >= deadline:
                    raise TimeoutError(f"timed out waiting for file lock: {filepath}")
                time.sleep(LOCK_POLL_INTERVAL)

        yield
    finally:
        if handle is not None:
            if locked:
                try:
                    handle.seek(0)
                    if os.name == "nt":
                        msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
                    else:
                        fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
                except OSError:
                    pass
            handle.close()
        FILE_LOCK.release()


def _read_config_unlocked(filepath: str) -> str:
    if not os.path.isfile(filepath):
        return ""
    with open(filepath, "r", encoding="utf8", errors="ignore") as handle:
        return handle.read()


def _write_config_unlocked(filepath: str, content: str) -> None:
    target = Path(filepath).resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_path = tempfile.mkstemp(
        prefix=f".{target.name}.",
        suffix=".tmp",
        dir=str(target.parent),
    )
    descriptor = fd
    try:
        with os.fdopen(descriptor, "w", encoding="utf8", newline="\n") as handle:
            descriptor = -1
            handle.write(content)

        deadline = time.monotonic() + LOCK_TIMEOUT
        while True:
            try:
                os.replace(temp_path, target)
                break
            except PermissionError:
                if time.monotonic() >= deadline:
                    raise
                time.sleep(LOCK_POLL_INTERVAL)
    finally:
        if descriptor >= 0:
            os.close(descriptor)
        try:
            os.remove(temp_path)
        except FileNotFoundError:
            pass


def _remove_section_unlocked(filepath: str, name: str) -> bool:
    if not os.path.isfile(filepath):
        return True

    preamble, sections = _parse_sections(_read_config_unlocked(filepath))
    key = _section_key(name)
    if key not in sections:
        return True

    sections.pop(key, None)
    _write_config_unlocked(filepath, _render_sections(preamble, sections))
    return True


def get_filename(target: str) -> str:
    target = normalize_target(target)

    if target not in set(CONVERT_TARGETS):
        return ""

    if "clash" in target:
        extension = "yaml"
    elif target == "singbox":
        extension = "json"
    elif target == "mixed":
        extension = "txt"
    else:
        extension = "conf"

    name = target.replace("&", "-").replace("=", "-")
    return f"{name}.{extension}"


def generate_conf(
    filepath: str,
    name: str,
    source: str,
    dest: str,
    target: str,
    emoji: bool = True,
    list_only: bool = True,
    ignore_exclude: bool = True,
) -> bool:
    if not filepath or not name or not source or not dest or not target:
        logger.error("invalidate arguments, so cannot execute subconverter")
        return False

    try:
        name = f"[{name.strip()}]"
        path = f"path={dest.strip()}"
        url = f"url={source.strip()}"
        goal, version = "", None

        if "&" not in target:
            goal = normalize_target(target)
        else:
            words = target.split("&", maxsplit=1)
            goal = normalize_target(words[0])

            array = words[1].strip().split("=", maxsplit=1)
            if len(array) == 2 and utils.is_number(array[1]):
                version = int(array[1])

        if goal == "surge":
            version = max(4, version or 5)

        remove_rules = f"expand={str(not list_only).lower()}"
        lines = [name, path, url, remove_rules]
        lines.append(f"target={goal}")

        if version is not None:
            lines.append(f"ver={version}")

        if list_only:
            lines.append("list=true")
        else:
            lines.append("list=false")

        if emoji:
            lines.extend(["emoji=true", "add_emoji=true"])
        else:
            lines.extend(["emoji=false", "add_emoji=false"])

        if ignore_exclude:
            lines.append("exclude=[到过]期|Expire|Traffic|剩余流量|时间|官网|产品|联系")

        lines.append("\n")
        content = "\n".join(lines)

        with _file_lock(filepath):
            preamble, sections = _parse_sections(_read_config_unlocked(filepath))
            _, additions = _parse_sections(content)
            for key, lines in additions.items():
                sections.pop(key, None)
                sections[key] = lines
            _write_config_unlocked(filepath, _render_sections(preamble, sections))

        return True
    except Exception as exc:
        logger.error(f"cannot generate subconverter config: {exc}")
        return False


def remove_conf(filepath: str, name: str) -> bool:
    if not filepath or not name:
        return False

    try:
        with _file_lock(filepath):
            return _remove_section_unlocked(filepath, name)
    except Exception as exc:
        logger.error(f"cannot remove subconverter config section: {exc}")
        return False


def clear_conf(filepath: str) -> bool:
    if not filepath:
        return False

    try:
        with _file_lock(filepath):
            if os.path.isfile(filepath):
                os.remove(filepath)
        return True
    except Exception as exc:
        logger.error(f"cannot clear subconverter config: {exc}")
        return False


def _resolve_local_source(raw: str, base_dir: Path) -> Path | None:
    try:
        if raw.lower().startswith("file://"):
            local_path = urllib.request.url2pathname(urllib.parse.urlsplit(raw).path)
            candidates = [Path(local_path)]
        else:
            candidate = Path(raw).expanduser()
            candidates = [candidate] if candidate.is_absolute() else [base_dir / candidate, Path.cwd() / candidate]

        for item in candidates:
            if item.is_file():
                return item.resolve()
    except OSError:
        return None
    return None


def _source_content_type(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix in (".yaml", ".yml"):
        return "text/yaml; charset=utf-8"
    if suffix == ".json":
        return "application/json; charset=utf-8"
    return "text/plain; charset=utf-8"


@contextlib.contextmanager
def _local_source_bridge(filepath: str, artifact: str):
    routes: dict[str, tuple[bytes, str]] = {}
    replacements: list[tuple[str, str, str]] = []
    server: http.server.ThreadingHTTPServer | None = None
    thread: threading.Thread | None = None

    try:
        with _file_lock(filepath):
            preamble, sections = _parse_sections(_read_config_unlocked(filepath))
            target_keys = [_section_key(artifact)] if artifact else list(sections.keys())
            pending: list[tuple[str, str, Path]] = []

            for key in target_keys:
                for line in sections.get(key, []):
                    stripped = line.strip()
                    if not stripped or stripped.startswith("#") or "=" not in line:
                        continue
                    option, value = line.split("=", 1)
                    if option.strip().casefold() != "url":
                        continue
                    raw = value.strip()
                    if not raw or "|" in raw:
                        continue
                    if URL_SCHEME.match(raw) and not raw.lower().startswith("file://"):
                        continue
                    resolved = _resolve_local_source(raw, Path(filepath).resolve().parent)
                    if resolved is not None:
                        pending.append((key, line, resolved))

            if pending:
                class _LocalSourceHandler(http.server.BaseHTTPRequestHandler):
                    def do_GET(self) -> None:
                        route = urllib.parse.urlsplit(self.path).path
                        entry = routes.get(route)
                        if entry is None:
                            self.send_response(404)
                            self.send_header("Content-Length", "0")
                            self.end_headers()
                            return

                        body, content_type = entry
                        self.send_response(200)
                        self.send_header("Content-Type", content_type)
                        self.send_header("Content-Length", str(len(body)))
                        self.send_header("Cache-Control", "no-store")
                        self.end_headers()
                        self.wfile.write(body)

                    def log_message(self, format: str, *args) -> None:
                        return

                server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _LocalSourceHandler)
                server.daemon_threads = True
                port = server.server_port
                seen_paths: dict[Path, str] = {}

                for key, old_line, path in pending:
                    token = seen_paths.get(path)
                    if token is None:
                        token = f"/local/{len(routes)}/{urllib.parse.quote(path.name)}"
                        routes[token] = (path.read_bytes(), _source_content_type(path))
                        seen_paths[path] = token
                    new_line = f"url=http://127.0.0.1:{port}{token}"
                    lines = sections[key]
                    for index, existing in enumerate(lines):
                        if existing == old_line:
                            lines[index] = new_line
                            break
                    replacements.append((key, old_line, new_line))

                _write_config_unlocked(filepath, _render_sections(preamble, sections))
                thread = threading.Thread(
                    target=server.serve_forever,
                    kwargs={"poll_interval": 0.1},
                    daemon=True,
                )
                thread.start()

        yield
    finally:
        if server is not None:
            if thread is not None and thread.is_alive():
                server.shutdown()
            server.server_close()
            if thread is not None:
                thread.join(timeout=5)

        if replacements:
            try:
                with _file_lock(filepath):
                    if os.path.isfile(filepath):
                        preamble, sections = _parse_sections(_read_config_unlocked(filepath))
                        modified = False
                        for key, old_line, new_line in replacements:
                            lines = sections.get(key)
                            if not lines:
                                continue
                            for index, existing in enumerate(lines):
                                if existing == new_line:
                                    lines[index] = old_line
                                    modified = True
                                    break
                        if modified:
                            _write_config_unlocked(filepath, _render_sections(preamble, sections))
            except Exception as exc:
                logger.error(f"cannot restore local source entries in generate config: {exc}")


def convert(binname: str = "", artifact: str = "", cleanup: bool = False, sub_dir: str = "") -> bool:
    s_dir = os.path.abspath(sub_dir) if sub_dir else getpath()
    try:
        prefix, pref = binaries.subconverter_command(sub_dir=s_dir)
    except Exception as exc:
        logger.error(f"cannot prepare subconverter binary: {exc}")
        return False

    utils.chmod(os.path.join(s_dir, binaries.subconverter_bin_name()))
    args = list(prefix) + ["-g", "-f", pref]
    if artifact is not None and "" != artifact:
        args.append("--artifact")
        args.append(artifact)

    conf_path = os.path.join(s_dir, "generate.ini")
    try:
        with _local_source_bridge(conf_path, artifact):
            success, _ = utils.cmd(args)
    except Exception as exc:
        logger.error(f"cannot execute subconverter: {exc}")
        return False
    finally:
        if cleanup and artifact:
            remove_conf(conf_path, artifact)

    return success


def getpath() -> str:
    return os.path.join(PATH, "subconverter")
