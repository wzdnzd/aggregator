#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""On-demand downloader and runtime resolver for mihomo and subconverter.

Standard library only so it can run standalone:
    python subscribe/binaries.py
"""

from __future__ import annotations

import contextlib
import gzip
import hashlib
import http.client
import logging
import os
import platform
import random
import re
import shutil
import ssl
import stat
import subprocess
import sys
import sysconfig
import tarfile
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path, PurePosixPath

try:
    import fcntl
except ImportError:
    fcntl = None

try:
    import msvcrt
except ImportError:
    msvcrt = None

try:
    import tomllib
except ImportError:
    tomllib = None

ROOT = Path(__file__).resolve().parent.parent
logger = logging.getLogger("binaries")

MIHOMO_RELEASES_URL = "https://github.com/MetaCubeX/mihomo/releases"
EXTENDED_RELEASES_URL = "https://github.com/Aethersailor/SubConverter-Extended/releases"
ASDLOK_RELEASES_URL = "https://github.com/asdlokj1qpi233/subconverter/releases"
ASDLOK_NIGHTLY_URL = "https://nightly.link/asdlokj1qpi233/subconverter/workflows/build.yml/master"

DEFAULT_SUBCONVERTER_SOURCES = ("extended", "asdlok-actions", "asdlok-release")
KNOWN_SUBCONVERTER_SOURCES = frozenset(DEFAULT_SUBCONVERTER_SOURCES)

ACTIONS_ARTIFACTS = {
    ("linux", "amd64"): "subconverter_linux64",
    ("linux", "arm64"): "subconverter_aarch64",
    ("linux", "armv7"): "subconverter_armv7",
    ("darwin", "amd64"): "subconverter_darwin64",
    ("darwin", "arm64"): "subconverter_darwinarm",
    ("windows", "amd64"): "subconverter_win64",
}

ASDLOK_RELEASE_ASSETS = {
    ("linux", "amd64"): "subconverter_linux64.tar.gz",
    ("linux", "arm64"): "subconverter_aarch64.tar.gz",
    ("linux", "armv7"): "subconverter_armv7.tar.gz",
    ("darwin", "amd64"): "subconverter_darwin64.tar.gz",
    ("darwin", "arm64"): "subconverter_darwinarm.tar.gz",
    ("windows", "amd64"): "subconverter_win64.7z",
}

GITHUB_HOSTS = {
    "github.com",
    "www.github.com",
    "raw.githubusercontent.com",
    "objects.githubusercontent.com",
    "release-assets.githubusercontent.com",
    "codeload.github.com",
}

LFS_POINTER_PREFIX = b"version https://git-lfs"
USER_AGENT = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/159.0.0.0 Safari/537.36"

_LOCK = threading.RLock()
_WARNED_EMOJI_PATHS: set[str] = set()


class BinaryDownloadError(RuntimeError):
    """Raised when a usable binary cannot be prepared."""


class _SourceUnavailable(BinaryDownloadError):
    """Raised when a source cannot serve this platform; skip to the next source."""


class _ArchiveValidationError(BinaryDownloadError):
    """Raised when an archive is corrupt, fails checksum or misses expected files."""


def _resolve_os(os_key: str | None = None) -> str:
    raw_os = (os_key or platform.system()).strip().lower()
    os_map = {"windows": "windows", "linux": "linux", "darwin": "darwin", "macos": "darwin", "mac": "darwin"}
    if raw_os not in os_map:
        raise BinaryDownloadError(f"Unsupported operating system: {os_key or platform.system()}")
    return os_map[raw_os]


def normalize_platform(os_key: str | None = None, arch: str | None = None) -> tuple[str, str]:
    resolved_os = _resolve_os(os_key)
    raw_arch = (arch or platform.machine()).strip().lower()
    if not raw_arch:
        sys_platform = sysconfig.get_platform().lower()
        for token, mapped in (
            ("arm64", "arm64"),
            ("aarch64", "arm64"),
            ("amd64", "amd64"),
            ("x86_64", "amd64"),
            ("win32", "amd64"),
        ):
            if token in sys_platform:
                raw_arch = mapped
                break
    arch_map = {
        "x86_64": "amd64",
        "amd64": "amd64",
        "x64": "amd64",
        "arm64": "arm64",
        "aarch64": "arm64",
        "armv7": "armv7",
        "armv7l": "armv7",
        "armhf": "armv7",
    }
    if raw_arch not in arch_map:
        raise BinaryDownloadError(f"Unsupported CPU architecture: {arch or platform.machine()}")
    return resolved_os, arch_map[raw_arch]


def mihomo_bin_name(os_key: str | None = None) -> str:
    return "mihomo.exe" if _resolve_os(os_key) == "windows" else "mihomo"


def subconverter_bin_name(os_key: str | None = None) -> str:
    return "subconverter.exe" if _resolve_os(os_key) == "windows" else "subconverter"


def which_bin() -> tuple[str, str]:
    return mihomo_bin_name(), subconverter_bin_name()


def is_usable_binary(path: str | Path) -> bool:
    p = Path(path)
    try:
        if not p.is_file() or p.stat().st_size == 0:
            return False
        with p.open("rb") as handle:
            head = handle.read(64)
        return not head.startswith(LFS_POINTER_PREFIX)
    except OSError:
        return False


def ensure_executable(path: Path) -> None:
    if os.name != "nt":
        try:
            path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
        except OSError as exc:
            logger.warning("Cannot set executable permission on %s: %s", path, exc)


@contextlib.contextmanager
def _binary_lock(name: str):
    prefix = name.strip().split(sep=":", maxsplit=1)[0]
    key = hashlib.sha256(name.encode("utf-8")).hexdigest()[:20]
    lock_file = Path(tempfile.gettempdir()) / f"{prefix}-bin-{key}.lock"
    with _LOCK:
        handle = lock_file.open("a+b")
        locked = False
        try:
            handle.seek(0, os.SEEK_END)
            if handle.tell() == 0:
                handle.write(b"\0")
                handle.flush()
            deadline = time.monotonic() + 300.0
            while True:
                try:
                    handle.seek(0)
                    if os.name == "nt" and msvcrt is not None:
                        msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                    elif fcntl is not None:
                        fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                    locked = True
                    break
                except OSError:
                    if time.monotonic() >= deadline:
                        raise TimeoutError(f"Timed out waiting for binary preparation lock: {name}")
                    time.sleep(0.2)
            yield
        finally:
            if locked:
                try:
                    handle.seek(0)
                    if os.name == "nt" and msvcrt is not None:
                        msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
                    elif fcntl is not None:
                        fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
                except OSError:
                    pass
            handle.close()


class _SafeRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: N802
        new_req = super().redirect_request(req, fp, code, msg, headers, newurl)
        if new_req is not None:
            old_host = urllib.parse.urlsplit(req.full_url).netloc.lower()
            new_host = urllib.parse.urlsplit(newurl).netloc.lower()
            if old_host != new_host:
                for key in ("Authorization", "Cookie"):
                    new_req.headers.pop(key, None)
                    new_req.unredirected_hdrs.pop(key, None)
        return new_req


def _build_opener(proxy: str = "") -> urllib.request.OpenerDirector:
    handlers: list[urllib.request.BaseHandler] = [
        _SafeRedirectHandler(),
        urllib.request.HTTPSHandler(context=ssl.create_default_context()),
    ]
    if proxy and proxy.strip():
        value = proxy.strip()
        handlers.append(urllib.request.ProxyHandler({"http": value, "https": value}))
    return urllib.request.build_opener(*handlers)


def _candidate_urls(url: str, gh_proxy: str, allow_gh_proxy: bool = True) -> list[str]:
    candidates = [url]
    if not allow_gh_proxy or not gh_proxy or not gh_proxy.strip():
        return candidates
    host = urllib.parse.urlsplit(url).netloc.lower().split(":")[0]
    if host not in GITHUB_HOSTS:
        return candidates
    prefixes: list[str] = []
    for item in gh_proxy.split(","):
        prefix = item.strip().rstrip("/")
        if prefix and prefix not in prefixes:
            prefixes.append(prefix)
    mirrored = [f"{prefix}/{url}" for prefix in prefixes]
    return mirrored + candidates


def _sleep_backoff(attempt: int) -> None:
    delay = min(30.0, 2 ** min(attempt, 5)) + random.uniform(0.0, 0.5)
    time.sleep(delay)


def _download_to_file(
    url: str,
    dest: Path,
    *,
    timeout: float = 60.0,
    retries: int = 4,
    proxy: str = "",
    gh_proxy: str = "",
    allow_gh_proxy: bool = True,
) -> str:
    opener = _build_opener(proxy)
    max_attempts = max(0, retries) + 1
    last_error: object = "unknown"

    for candidate in _candidate_urls(url, gh_proxy, allow_gh_proxy):
        for attempt in range(max_attempts):
            try:
                req = urllib.request.Request(
                    candidate,
                    headers={"User-Agent": USER_AGENT, "Accept": "*/*"},
                    method="GET",
                )
                with opener.open(req, timeout=max(1.0, timeout)) as resp, dest.open("wb") as out:
                    while True:
                        chunk = resp.read(256 * 1024)
                        if not chunk:
                            break
                        out.write(chunk)
                    final_url = resp.geturl()
                if not dest.is_file() or dest.stat().st_size == 0:
                    raise OSError("Downloaded file is empty")
                return final_url
            except urllib.error.HTTPError as exc:
                last_error = f"HTTP {exc.code}"
                try:
                    exc.close()
                except Exception:
                    pass
                if exc.code in (403, 404, 410):
                    logger.warning("HTTP %s received, skipping URL: %s", exc.code, candidate)
                    break
                if not (exc.code in (408, 425, 429) or 500 <= exc.code < 600):
                    break
            except (urllib.error.URLError, TimeoutError, OSError, http.client.HTTPException) as exc:
                last_error = exc

            if attempt + 1 < max_attempts:
                logger.warning(
                    "Download attempt %s/%s failed for %s: %s; retrying shortly",
                    attempt + 1,
                    max_attempts,
                    candidate,
                    last_error,
                )
                _sleep_backoff(attempt)
        logger.warning("Candidate download URL failed, trying next: %s (%s)", candidate, last_error)

    raise BinaryDownloadError(f"Download failed: {url} ({last_error})")


def _normalize_version_tag(version: str | None) -> str:
    value = (version or "latest").strip()
    if not value or value.lower() == "latest":
        return "latest"
    if value[0].isdigit():
        return f"v{value}"
    return value


def _valid_tag(value: str) -> bool:
    return bool(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}", value))


def _resolve_latest_tag(
    releases_url: str,
    *,
    timeout: float,
    retries: int,
    proxy: str,
    gh_proxy: str,
    version_txt: bool = False,
) -> str:
    with tempfile.TemporaryDirectory(prefix="binaries-tag-") as tmp:
        if version_txt:
            version_file = Path(tmp) / "version.txt"
            try:
                _download_to_file(
                    f"{releases_url.rstrip('/')}/latest/download/version.txt",
                    version_file,
                    timeout=timeout,
                    retries=retries,
                    proxy=proxy,
                    gh_proxy=gh_proxy,
                )
                tag = version_file.read_text(encoding="utf-8", errors="replace").strip()
                if _valid_tag(tag):
                    return tag
            except Exception as exc:
                logger.warning("Failed to resolve version via version.txt, trying latest redirect: %s", exc)

        html_file = Path(tmp) / "latest.html"
        final_url = _download_to_file(
            f"{releases_url.rstrip('/')}/latest",
            html_file,
            timeout=timeout,
            retries=retries,
            proxy=proxy,
            gh_proxy=gh_proxy,
        )
        path = urllib.parse.urlsplit(final_url).path
        match = re.search(r"/tag/([^/?#]+)", path)
        if not match:
            raise BinaryDownloadError(f"Cannot parse latest tag from redirect URL: {final_url}")
        tag = urllib.parse.unquote(match.group(1)).strip()
        if not _valid_tag(tag):
            raise BinaryDownloadError(f"Invalid tag parsed from redirect: {tag}")
        return tag


def _replace_with_retry(src: Path, dst: Path, attempts: int = 10) -> None:
    for index in range(attempts):
        try:
            os.replace(src, dst)
            return
        except PermissionError:
            if index == attempts - 1:
                raise
            time.sleep(0.5)


def _atomic_write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent))
    temp_path = Path(temp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(content)
        _replace_with_retry(temp_path, path)
    finally:
        temp_path.unlink(missing_ok=True)


def _format_url_template(url: str, tag: str, os_key: str, arch: str) -> str:
    return url.replace("{version}", tag).replace("{tag}", tag).replace("{os}", os_key).replace("{arch}", arch)


def _mihomo_asset_name(os_key: str, arch: str, tag: str) -> str:
    if os_key == "windows" and arch in ("amd64", "arm64"):
        return f"mihomo-windows-{arch}-{tag}.zip"
    if os_key in ("linux", "darwin") and arch in ("amd64", "arm64", "armv7"):
        return f"mihomo-{os_key}-{arch}-{tag}.gz"
    raise BinaryDownloadError(f"mihomo does not provide a prebuilt binary for {os_key}/{arch}")


def _install_mihomo_archive(archive: Path, dst_bin: Path, os_key: str) -> None:
    fd, tmp_name = tempfile.mkstemp(prefix=f".{dst_bin.name}.", suffix=".tmp", dir=str(dst_bin.parent))
    os.close(fd)
    tmp_out = Path(tmp_name)
    try:
        with archive.open("rb") as handle:
            magic = handle.read(4)

        if magic.startswith(b"PK"):
            with zipfile.ZipFile(archive) as zf:
                candidates = []
                canonical = dst_bin.name.lower()
                for info in zf.infolist():
                    name = PurePosixPath(info.filename.replace("\\", "/")).name
                    lower = name.lower()
                    if info.is_dir() or not name or name.startswith("."):
                        continue
                    if lower.endswith((".sha256", ".sha256sum", ".txt", ".md", ".yml", ".yaml", ".json")):
                        continue
                    if lower == canonical:
                        candidates.append((0, info))
                    elif lower.startswith("mihomo") and (
                        lower.endswith(".exe") if os_key == "windows" else not lower.endswith(".exe")
                    ):
                        candidates.append((1, info))
                if not candidates:
                    raise _ArchiveValidationError(f"mihomo executable not found in archive: {archive.name}")
                candidates.sort(key=lambda item: item[0])
                with zf.open(candidates[0][1]) as src, tmp_out.open("wb") as out:
                    shutil.copyfileobj(src, out, length=256 * 1024)
        elif magic.startswith(b"\x1f\x8b"):
            with gzip.open(archive, "rb") as src, tmp_out.open("wb") as out:
                shutil.copyfileobj(src, out, length=256 * 1024)
        else:
            shutil.copyfile(archive, tmp_out)

        ensure_executable(tmp_out)
        if not is_usable_binary(tmp_out):
            raise _ArchiveValidationError("Extracted mihomo file is empty or an LFS pointer")
        _replace_with_retry(tmp_out, dst_bin)
    finally:
        tmp_out.unlink(missing_ok=True)


def ensure_mihomo(
    mihomo_dir: str | Path | None = None,
    *,
    version: str = "latest",
    mihomo_url: str = "",
    gh_proxy: str = "",
    proxy: str = "",
    retries: int = 4,
    timeout: float = 60.0,
    force: bool = False,
    os_key: str | None = None,
    arch: str | None = None,
) -> str:
    resolved_os, resolved_arch = normalize_platform(os_key, arch)
    m_dir = Path(mihomo_dir).resolve() if mihomo_dir else (ROOT / "clash")
    dst = m_dir / mihomo_bin_name(resolved_os)

    with _binary_lock(f"mihomo:{m_dir}"):
        m_dir.mkdir(parents=True, exist_ok=True)
        if not force and is_usable_binary(dst):
            ensure_executable(dst)
            return str(dst)

        if not force:
            short = (
                "amd" if resolved_arch == "amd64" else "arm" if resolved_arch in ("arm64", "armv7") else resolved_arch
            )
            ext = ".exe" if resolved_os == "windows" else ""
            legacy_names = [f"clash-{resolved_os}-{short}{ext}", f"clash-{resolved_os}{ext}"]
            for legacy_name in dict.fromkeys(legacy_names):
                legacy = m_dir / legacy_name
                if legacy == dst or not is_usable_binary(legacy):
                    continue
                try:
                    ensure_executable(legacy)
                    _replace_with_retry(legacy, dst)
                    logger.info("Renamed legacy local binary: %s -> %s", legacy_name, dst.name)
                    return str(dst)
                except OSError as exc:
                    logger.warning("Failed to rename legacy binary %s, will download: %s", legacy, exc)

        errors: list[str] = []
        resolved_tag: str | None = None

        def current_tag() -> str:
            nonlocal resolved_tag
            if resolved_tag is None:
                normalized = _normalize_version_tag(version)
                if normalized != "latest":
                    resolved_tag = normalized
                else:
                    resolved_tag = _resolve_latest_tag(
                        MIHOMO_RELEASES_URL,
                        timeout=timeout,
                        retries=retries,
                        proxy=proxy,
                        gh_proxy=gh_proxy,
                        version_txt=True,
                    )
            return resolved_tag

        urls: list[str] = []
        custom_url = (mihomo_url or "").strip()
        if custom_url:
            if "{version}" in custom_url or "{tag}" in custom_url:
                try:
                    urls.append(_format_url_template(custom_url, current_tag(), resolved_os, resolved_arch))
                except Exception as exc:
                    logger.warning("Failed to resolve version for custom mihomo URL template: %s", exc)
            else:
                urls.append(_format_url_template(custom_url, "", resolved_os, resolved_arch))

        try:
            tag = current_tag()
            asset = _mihomo_asset_name(resolved_os, resolved_arch, tag)
            default_url = f"{MIHOMO_RELEASES_URL.rstrip('/')}/download/{tag}/{asset}"
            if default_url not in urls:
                urls.append(default_url)
        except Exception as exc:
            logger.warning("Failed to build default mihomo download URL: %s", exc)
            errors.append(f"default: {exc}")

        with tempfile.TemporaryDirectory(prefix=".mihomo-dl-", dir=str(m_dir)) as tmp_dir:
            for index, url in enumerate(urls):
                archive = Path(tmp_dir) / f"mihomo-download-{index}.bin"
                try:
                    logger.info("Downloading mihomo from %s", url)
                    _download_to_file(
                        url,
                        archive,
                        timeout=timeout,
                        retries=retries,
                        proxy=proxy,
                        gh_proxy=gh_proxy,
                    )
                    _install_mihomo_archive(archive, dst, resolved_os)
                    logger.info("mihomo is ready: %s", dst)
                    return str(dst)
                except Exception as exc:
                    errors.append(f"{url}: {exc}")
                    logger.warning("mihomo source failed (%s): %s", url, exc)
                    archive.unlink(missing_ok=True)

    raise BinaryDownloadError("All mihomo download sources failed:\n" + "\n".join(errors))


def _safe_extract_archive(archive: Path, dest: Path) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    dest_root = dest.resolve()

    def check_name(raw_name: str) -> None:
        normalized = raw_name.replace("\\", "/")
        p = PurePosixPath(normalized)
        if p.is_absolute() or ".." in p.parts or (p.parts and ":" in p.parts[0]):
            raise _ArchiveValidationError(f"Unsafe archive path: {raw_name}")
        target = Path(os.path.normpath(os.path.join(str(dest_root), *p.parts)))
        if target != dest_root and dest_root not in target.parents:
            raise _ArchiveValidationError(f"Archive path escapes destination: {raw_name}")

    with archive.open("rb") as handle:
        magic = handle.read(6)

    try:
        if magic.startswith(b"PK"):
            with zipfile.ZipFile(archive) as zf:
                for info in zf.infolist():
                    check_name(info.filename)
                zf.extractall(dest_root)
            return

        if magic.startswith(b"7z\xbc\xaf\x27\x1c"):
            _extract_7z(archive, dest_root)
            return

        if magic.startswith(b"\x1f\x8b") or tarfile.is_tarfile(archive):
            with tarfile.open(archive, "r:*") as tf:
                for member in tf.getmembers():
                    check_name(member.name)
                if sys.version_info >= (3, 11, 4):
                    tf.extractall(dest_root, filter="data")
                else:
                    tf.extractall(dest_root)
            return
    except _ArchiveValidationError:
        raise
    except Exception as exc:
        raise _ArchiveValidationError(f"Failed to extract {archive.name}: {exc}") from exc

    raise _ArchiveValidationError(f"Unrecognized archive format: {archive.name}")


def _extract_7z(archive: Path, dest: Path) -> None:
    try:
        import py7zr  # type: ignore

        try:
            with py7zr.SevenZipFile(str(archive), mode="r") as zf:
                zf.extractall(path=str(dest))
            if any(p.is_file() and p.name.lower().startswith("subconverter") for p in dest.rglob("*")):
                return
        except Exception as exc:
            logger.warning("py7zr extraction failed, trying system tools: %s", exc)
    except ImportError:
        pass

    for exe_name in ("7z", "7za"):
        exe = shutil.which(exe_name)
        if not exe:
            continue
        proc = subprocess.run(
            [exe, "x", "-y", f"-o{str(dest)}", str(archive)],
            capture_output=True,
            timeout=300,
        )
        if proc.returncode == 0:
            return
        logger.warning(
            "%s exited with code %s: %s",
            exe_name,
            proc.returncode,
            proc.stderr.decode("utf-8", "replace")[-300:],
        )

    tar_candidates: list[str] = []
    if os.name == "nt":
        sys_tar = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "tar.exe"
        if sys_tar.is_file():
            tar_candidates.append(str(sys_tar))
    path_tar = shutil.which("tar")
    if path_tar and path_tar not in tar_candidates:
        tar_candidates.append(path_tar)

    for tar_exe in tar_candidates:
        proc = subprocess.run(
            [tar_exe, "-xf", str(archive), "-C", str(dest)],
            capture_output=True,
            timeout=300,
        )
        has_binary = any(p.is_file() and p.name.lower().startswith("subconverter") for p in dest.rglob("*"))
        if has_binary:
            if proc.returncode != 0:
                logger.warning("tar reported non-fatal warnings, but subconverter binary was extracted")
            return
        logger.warning("tar extraction failed (%s): %s", tar_exe, proc.stderr.decode("utf-8", "replace")[-300:])

    raise _ArchiveValidationError(
        "Cannot extract .7z archive (install 7-Zip or py7zr, or use the Actions/Extended source)"
    )


def _unwrap_payload(staging: Path, bin_name: str) -> Path:
    current = staging
    for _ in range(5):
        if (current / bin_name).is_file():
            return current
        children = list(current.iterdir())
        if len(children) == 1 and children[0].is_dir():
            current = children[0]
            continue
        break

    matches = [p for p in staging.rglob(bin_name) if p.is_file() and "SCE-RUNTIME" not in p.parts]
    matches.sort(key=lambda p: (len(p.parts), str(p)))
    if matches:
        return matches[0].parent
    raise _ArchiveValidationError(f"Executable {bin_name} not found in archive")


def _normalize_extended_layout(sub_dir: Path) -> None:
    nested = sub_dir / "base"
    if not nested.is_dir():
        return
    if not any((nested / marker).exists() for marker in ("snippets", "config", "pref.example.toml")):
        return
    # Keep Extended's full base/ directory and mirror resources to the runtime root.
    for child in list(nested.iterdir()):
        if child.name == "base":
            continue
        dest = sub_dir / child.name
        if child.is_dir():
            shutil.copytree(child, dest, dirs_exist_ok=True)
        elif child.is_file():
            shutil.copy2(child, dest)
    inner_base = nested / "base"
    if inner_base.is_dir():
        for child in list(inner_base.iterdir()):
            dest = nested / child.name
            if child.resolve() == dest.resolve():
                continue
            if child.is_dir():
                shutil.copytree(child, dest, dirs_exist_ok=True)
            elif child.is_file():
                shutil.copy2(child, dest)


def _ensure_pref(sub_dir: Path) -> Path:
    pref = sub_dir / "pref.toml"
    if pref.is_file() and pref.stat().st_size > 0:
        return pref

    example = sub_dir / "pref.example.toml"
    if not example.is_file():
        candidates = sorted(sub_dir.rglob("pref.example.toml"), key=lambda p: len(p.parts))
        example = candidates[0] if candidates else None

    if example and example.is_file():
        content = example.read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n")
    else:
        content = '[emojis]\nenabled = true\n\n[[emojis.emoji]]\nimport = "snippets/emoji.toml"\n'

    lines = content.split("\n")
    out_lines: list[str] = []
    in_emojis = False
    has_emojis = False
    for line in lines:
        header = re.match(r"^\s*\[([^\[\]]+)\]\s*$", line)
        if header:
            in_emojis = header.group(1).strip().lower() == "emojis"
            has_emojis = has_emojis or in_emojis
        if in_emojis:
            line = re.sub(r"^(\s*enabled\s*=\s*)false\b", r"\1true", line, flags=re.IGNORECASE)
        out_lines.append(line)

    content = "\n".join(out_lines)
    if "emoji.toml" not in content:
        import_block = '[[emojis.emoji]]\nimport = "snippets/emoji.toml"\n'
        if has_emojis:
            match = re.search(r"(?im)^\[emojis\]\s*$", content)
            if match:
                next_sec = re.search(r"(?m)^\[", content[match.end() :])
                pos = match.end() + (next_sec.start() if next_sec else len(content) - match.end())
                content = content[:pos].rstrip() + "\n\n" + import_block + "\n" + content[pos:].lstrip("\n")
        else:
            content = (
                content.rstrip() + '\n\n[emojis]\nenabled = true\n\n[[emojis.emoji]]\nimport = "snippets/emoji.toml"\n'
            )

    _atomic_write_text(pref, content)
    return pref


def _resolve_custom_emoji(sub_dir: Path, emoji_custom: str | Path | None) -> Path | None:
    if emoji_custom and str(emoji_custom).strip():
        raw = Path(str(emoji_custom).strip()).expanduser()
        candidates = [raw] if raw.is_absolute() else [Path.cwd() / raw, sub_dir / raw]
        for candidate in candidates:
            if candidate.is_file():
                return candidate.resolve()
        key = str(raw)
        if key not in _WARNED_EMOJI_PATHS:
            logger.warning("Custom emoji file not found, using default rules: %s", raw)
            _WARNED_EMOJI_PATHS.add(key)
        return None

    for candidate in (sub_dir / "emoji.custom.toml", ROOT / "subconverter" / "emoji.custom.toml"):
        if candidate.is_file():
            return candidate.resolve()
    return None


def _apply_custom_emoji(sub_dir: Path, emoji_custom: str | Path | None = None) -> None:
    snippets_dir = sub_dir / "snippets"
    snippets_dir.mkdir(parents=True, exist_ok=True)
    target = snippets_dir / "emoji.toml"
    pristine_cache = sub_dir / ".emoji.default.toml"

    if pristine_cache.is_file():
        base = pristine_cache.read_text(encoding="utf-8")
    elif target.is_file():
        base = target.read_text(encoding="utf-8")
        _atomic_write_text(pristine_cache, base)
    else:
        base = ""
        _atomic_write_text(pristine_cache, base)

    custom_path = _resolve_custom_emoji(sub_dir, emoji_custom)
    custom = ""
    if custom_path is not None:
        custom = custom_path.read_text(encoding="utf-8").replace("\r\n", "\n").strip()

    base_normalized = base.replace("\r\n", "\n").strip("\n")
    if custom:
        merged = (
            base_normalized.rstrip() + "\n\n" + custom.strip() + "\n"
            if base_normalized.strip()
            else custom.strip() + "\n"
        )
    else:
        merged = (base_normalized.rstrip() + "\n") if base_normalized.strip() else ""

    if tomllib is not None and merged.strip():
        try:
            tomllib.loads(merged)
        except Exception as exc:
            label = str(custom_path) if custom_path else "emoji.toml"
            raise BinaryDownloadError(f"Emoji rules failed TOML validation ({label}): {exc}") from exc

    current = target.read_text(encoding="utf-8").replace("\r\n", "\n") if target.is_file() else None
    if current != merged:
        _atomic_write_text(target, merged)


def _finalize_subconverter(sub_dir: Path, emoji_custom: str | Path | None, fresh: bool) -> None:
    if fresh or not (sub_dir / "snippets" / "emoji.toml").is_file():
        _normalize_extended_layout(sub_dir)
        snippet = sub_dir / "snippets" / "emoji.toml"
        if snippet.is_file():
            _atomic_write_text(sub_dir / ".emoji.default.toml", snippet.read_text(encoding="utf-8"))
    _ensure_pref(sub_dir)
    _apply_custom_emoji(sub_dir, emoji_custom)


def _extended_asset_name(os_key: str, arch: str, tag: str) -> str:
    if os_key == "windows" and arch == "amd64":
        return f"SubConverter-Extended-{tag}-windows-amd64.zip"
    if os_key == "linux" and arch in ("amd64", "arm64", "armv7"):
        return f"SubConverter-Extended-{tag}-linux-{arch}.tar.gz"
    raise _SourceUnavailable(f"SubConverter-Extended has no prebuilt asset for {os_key}/{arch}")


def _verify_extended_sha256(archive: Path, asset_name: str, tag: str, tmp_dir: Path, opts: dict) -> None:
    sums_file = tmp_dir / "SHA256SUMS"
    sums_url = f"{EXTENDED_RELEASES_URL.rstrip('/')}/download/{tag}/SHA256SUMS"
    try:
        _download_to_file(sums_url, sums_file, **_download_kwargs(opts))
    except Exception as exc:
        logger.warning("Could not fetch Extended SHA256SUMS, skipping checksum verification: %s", exc)
        return

    expected = ""
    for line in sums_file.read_text(encoding="utf-8", errors="replace").splitlines():
        parts = line.strip().split()
        if len(parts) >= 2 and parts[-1].lstrip("*") == asset_name:
            expected = parts[0].strip().lower()
            break
    if not expected:
        logger.warning("%s not listed in SHA256SUMS, skipping checksum verification", asset_name)
        return
    digest = hashlib.sha256(archive.read_bytes()).hexdigest().lower()
    if digest != expected:
        raise _ArchiveValidationError(f"SHA256 mismatch for {asset_name}: expected {expected}, got {digest}")


def _download_kwargs(opts: dict) -> dict:
    return {
        "timeout": opts["timeout"],
        "retries": opts["retries"],
        "proxy": opts["proxy"],
        "gh_proxy": opts["gh_proxy"],
    }


def _install_from_archive(archive: Path, sub_dir: Path, bin_name: str, emoji_custom: str | Path | None) -> None:
    with tempfile.TemporaryDirectory(prefix=".extract-", dir=str(sub_dir.parent)) as stage_name:
        staging = Path(stage_name)
        _safe_extract_archive(archive, staging)
        payload_root = _unwrap_payload(staging, bin_name)
        try:
            shutil.copytree(payload_root, sub_dir, dirs_exist_ok=True)
        except shutil.Error as exc:
            raise _ArchiveValidationError(f"Failed to copy subconverter runtime files: {exc}") from exc

    dst = sub_dir / bin_name
    ensure_executable(dst)
    if not is_usable_binary(dst):
        raise _ArchiveValidationError(f"Installed {bin_name} is not usable")
    _finalize_subconverter(sub_dir, emoji_custom, fresh=True)


def _fetch_subconverter_from_source(
    source: str,
    sub_dir: Path,
    version: str,
    os_key: str,
    arch: str,
    opts: dict,
) -> None:
    bin_name = subconverter_bin_name(os_key)
    sub_dir.parent.mkdir(parents=True, exist_ok=True)
    sub_dir.mkdir(parents=True, exist_ok=True)
    dl_kwargs = _download_kwargs(opts)

    with tempfile.TemporaryDirectory(prefix=".subc-dl-", dir=str(sub_dir.parent)) as tmp_name:
        tmp_dir = Path(tmp_name)
        if source == "extended":
            if os_key == "darwin":
                raise _SourceUnavailable("SubConverter-Extended has no macOS build")
            normalized = _normalize_version_tag(version)
            tag = (
                _resolve_latest_tag(
                    EXTENDED_RELEASES_URL,
                    timeout=opts["timeout"],
                    retries=opts["retries"],
                    proxy=opts["proxy"],
                    gh_proxy=opts["gh_proxy"],
                )
                if normalized == "latest"
                else normalized
            )
            asset = _extended_asset_name(os_key, arch, tag)
            url = f"{EXTENDED_RELEASES_URL.rstrip('/')}/download/{tag}/{asset}"
            archive = tmp_dir / asset
            logger.info("[extended] Downloading %s", url)
            _download_to_file(url, archive, **dl_kwargs)
            _verify_extended_sha256(archive, asset, tag, tmp_dir, opts)
            _install_from_archive(archive, sub_dir, bin_name, opts.get("emoji_custom"))
            return

        if source == "asdlok-actions":
            artifact = ACTIONS_ARTIFACTS.get((os_key, arch))
            if not artifact:
                raise _SourceUnavailable(f"asdlok Actions has no build artifact for {os_key}/{arch}")
            url = f"{ASDLOK_NIGHTLY_URL}/{artifact}.zip"
            archive = tmp_dir / f"{artifact}.zip"
            logger.info("[asdlok-actions] Downloading %s via nightly.link", url)
            _download_to_file(
                url,
                archive,
                timeout=opts["timeout"],
                retries=min(opts["retries"], 2),
                proxy=opts["proxy"],
                gh_proxy=opts["gh_proxy"],
                allow_gh_proxy=False,
            )
            if not zipfile.is_zipfile(archive):
                raise _SourceUnavailable("nightly.link did not return a valid zip (artifact may have expired)")
            _install_from_archive(archive, sub_dir, bin_name, opts.get("emoji_custom"))
            return

        if source == "asdlok-release":
            asset = ASDLOK_RELEASE_ASSETS.get((os_key, arch))
            if not asset:
                raise _SourceUnavailable(f"asdlok Release has no asset for {os_key}/{arch}")
            normalized = _normalize_version_tag(version)
            release_base = f"{ASDLOK_RELEASES_URL.rstrip('/')}"
            if normalized == "latest":
                url = f"{release_base}/latest/download/{asset}"
            else:
                url = f"{release_base}/download/{normalized}/{asset}"
            archive = tmp_dir / asset
            logger.info("[asdlok-release] Downloading %s", url)
            _download_to_file(url, archive, **dl_kwargs)
            _install_from_archive(archive, sub_dir, bin_name, opts.get("emoji_custom"))
            return

    raise _SourceUnavailable(f"Unknown subconverter source: {source}")


def _parse_subconverter_sources(raw: str | list[str] | tuple[str, ...] | None) -> list[str]:
    if raw is None:
        items = list(DEFAULT_SUBCONVERTER_SOURCES)
    elif isinstance(raw, str):
        items = [part.strip().lower() for part in raw.split(",") if part.strip()]
    else:
        items = [str(part).strip().lower() for part in raw if str(part).strip()]

    if len(items) == 1 and items[0] in ("none", "off", "false"):
        return []
    result: list[str] = []
    for item in items:
        if item not in KNOWN_SUBCONVERTER_SOURCES:
            raise BinaryDownloadError(
                f"Unknown subconverter source: {item} " "(allowed: extended, asdlok-actions, asdlok-release, none)"
            )
        if item not in result:
            result.append(item)
    return result


def ensure_subconverter(
    sub_dir: str | Path | None = None,
    *,
    version: str = "latest",
    sources: str | list[str] | tuple[str, ...] | None = None,
    subconverter_url: str = "",
    emoji_custom: str | Path | None = None,
    gh_proxy: str = "",
    proxy: str = "",
    retries: int = 4,
    timeout: float = 60.0,
    force: bool = False,
    os_key: str | None = None,
    arch: str | None = None,
) -> str:
    resolved_os, resolved_arch = normalize_platform(os_key, arch)
    source_list = _parse_subconverter_sources(sources)
    s_dir = Path(sub_dir).resolve() if sub_dir else (ROOT / "subconverter")
    dst = s_dir / subconverter_bin_name(resolved_os)

    opts = {
        "timeout": float(timeout),
        "retries": max(0, int(retries)),
        "proxy": proxy or "",
        "gh_proxy": gh_proxy or "",
        "emoji_custom": emoji_custom,
    }

    with _binary_lock(f"subconverter:{s_dir}"):
        s_dir.mkdir(parents=True, exist_ok=True)
        if not force and is_usable_binary(dst):
            ensure_executable(dst)
            _finalize_subconverter(s_dir, emoji_custom, fresh=False)
            return str(dst)

        attempts: list[tuple[str, str]] = []
        custom_url = (subconverter_url or "").strip()
        if custom_url:
            tag = ""
            if "{version}" in custom_url or "{tag}" in custom_url:
                normalized = _normalize_version_tag(version)
                if normalized == "latest":
                    tag = _resolve_latest_tag(
                        EXTENDED_RELEASES_URL if resolved_os != "darwin" else ASDLOK_RELEASES_URL,
                        timeout=opts["timeout"],
                        retries=opts["retries"],
                        proxy=opts["proxy"],
                        gh_proxy=opts["gh_proxy"],
                    )
                else:
                    tag = normalized
            attempts.append(("custom", _format_url_template(custom_url, tag, resolved_os, resolved_arch)))
        for item in source_list:
            attempts.append((item, ""))

        errors: list[str] = []
        bin_name = subconverter_bin_name(resolved_os)
        dl_kwargs = _download_kwargs(opts)
        for label, custom in attempts:
            validation_retries = min(opts["retries"], 2) + 1
            for val_attempt in range(validation_retries):
                try:
                    if label == "custom":
                        sub_dir.parent.mkdir(parents=True, exist_ok=True)
                        with tempfile.TemporaryDirectory(prefix=".subc-url-", dir=str(sub_dir.parent)) as tmp_name:
                            archive = Path(tmp_name) / "subconverter-package.bin"
                            logger.info("[custom] Downloading subconverter from %s", custom)
                            _download_to_file(custom, archive, **dl_kwargs)
                            _install_from_archive(archive, s_dir, bin_name, emoji_custom)
                    else:
                        _fetch_subconverter_from_source(label, s_dir, version, resolved_os, resolved_arch, opts)
                    logger.info("subconverter is ready (%s): %s", label, dst)
                    return str(dst)
                except _ArchiveValidationError as exc:
                    errors.append(f"{label} (attempt {val_attempt + 1}): {exc}")
                    logger.warning(
                        "subconverter archive validation failed (%s, %s/%s): %s",
                        label,
                        val_attempt + 1,
                        validation_retries,
                        exc,
                    )
                    if val_attempt + 1 < validation_retries:
                        _sleep_backoff(val_attempt)
                except _SourceUnavailable as exc:
                    logger.info("subconverter source %s unavailable, trying next: %s", label, exc)
                    errors.append(f"{label}: {exc}")
                    break
                except Exception as exc:
                    logger.warning("subconverter source %s failed, trying next: %s", label, exc)
                    errors.append(f"{label}: {exc}")
                    break

        detail = "\n".join(f"  - {e}" for e in errors) if errors else "  - No subconverter sources configured"
        raise BinaryDownloadError(f"All subconverter download sources failed:\n{detail}")


def subconverter_command(
    sub_dir: str | Path | None = None,
    *,
    emoji_custom: str | Path | None = None,
    **kwargs: object,
) -> tuple[list[str], str]:
    s_dir = Path(sub_dir).resolve() if sub_dir else (ROOT / "subconverter")
    bin_path = Path(ensure_subconverter(sub_dir=s_dir, emoji_custom=emoji_custom, **kwargs))
    pref_path = _ensure_pref(s_dir)
    prefix = _build_runtime_prefix(s_dir, bin_path)
    return prefix, str(pref_path)


def _build_runtime_prefix(sub_dir: Path, bin_path: Path) -> list[str]:
    if os.name == "nt" or bin_path.name.endswith(".exe"):
        return [str(bin_path)]

    loader, lib_dirs = _find_bundled_loader(sub_dir)
    if loader is None:
        return [str(bin_path)]

    prefix = [str(loader)]
    if lib_dirs:
        prefix.extend(["--library-path", ":".join(lib_dirs)])
    prefix.append(str(bin_path))
    return prefix


def _find_bundled_loader(sub_dir: Path) -> tuple[Path | None, list[str]]:
    loader_patterns = ("lib*/**/ld-linux-*.so*", "usr/lib*/**/ld-linux-*.so*")
    loaders: list[Path] = []
    for pattern in loader_patterns:
        for candidate in sorted(sub_dir.glob(pattern)):
            if candidate.is_file() and candidate not in loaders:
                loaders.append(candidate)

    if not loaders:
        return None, []

    arch_hint = (
        "x86-64"
        if platform.machine().lower() in ("x86_64", "amd64")
        else ("aarch64" if platform.machine().lower() in ("arm64", "aarch64") else "arm")
    )
    loaders.sort(key=lambda p: (0 if arch_hint in p.name else 1, len(p.parts), str(p)))
    loader = loaders[0].resolve()

    lib_dirs: list[str] = []
    base_dirs = [sub_dir / "lib", sub_dir / "lib64", sub_dir / "usr/lib", sub_dir / "usr/lib64"]
    for base in base_dirs:
        if not base.is_dir():
            continue
        for entry in [base, *sorted(base.iterdir())]:
            if entry.is_dir():
                value = str(entry.resolve())
                if value not in lib_dirs:
                    lib_dirs.append(value)

    return loader, lib_dirs


def _env_bool(name: str, default: bool = False) -> bool:
    raw = os.environ.get(name, "").strip().lower()
    if not raw:
        return default
    return raw in ("1", "true", "yes", "on")


def build_arg_parser() -> object:
    import argparse

    parser = argparse.ArgumentParser(
        description=("Prepare mihomo and subconverter on demand " "(uses an existing usable local binary first)."),
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument(
        "--only",
        choices=("all", "mihomo", "subconverter"),
        default=os.environ.get("BINARIES_ONLY", "all"),
        help="prepare only the selected component",
    )
    parser.add_argument(
        "--dest",
        default=os.environ.get("BINARIES_DEST", ""),
        help="shared output directory for both binaries (overridden by --mihomo-dir/--subconverter-dir)",
    )
    parser.add_argument(
        "--mihomo-dir",
        default=os.environ.get("MIHOMO_DIR", ""),
        help="mihomo output directory (default: <repo>/clash or --dest)",
    )
    parser.add_argument(
        "--subconverter-dir",
        default=os.environ.get("SUBCONVERTER_DIR", ""),
        help="subconverter runtime directory (default: <repo>/subconverter or --dest)",
    )
    parser.add_argument(
        "--gh-proxy",
        default=os.environ.get("GH_PROXY", ""),
        help="GitHub URL prefix mirror(s), comma-separated (falls back to direct URL)",
    )
    parser.add_argument(
        "--proxy",
        default=os.environ.get("DOWNLOAD_PROXY", ""),
        help="HTTP/SOCKS network proxy (default: system or HTTPS_PROXY env proxy)",
    )
    parser.add_argument(
        "--mihomo-version",
        default=os.environ.get("MIHOMO_VERSION", "latest"),
        help="mihomo release tag, e.g. v1.19.36 or latest",
    )
    parser.add_argument(
        "--subconverter-version",
        default=os.environ.get("SUBCONVERTER_VERSION", "latest"),
        help="subconverter release tag (applies to release sources)",
    )
    parser.add_argument(
        "--subconverter-sources",
        default=os.environ.get("SUBCONVERTER_SOURCES", ",".join(DEFAULT_SUBCONVERTER_SOURCES)),
        help="subconverter source priority, comma-separated (use 'none' to disable fallback sources)",
    )
    parser.add_argument(
        "--mihomo-url",
        default=os.environ.get("MIHOMO_URL", ""),
        help="custom mihomo URL or template (supports {version}/{os}/{arch})",
    )
    parser.add_argument(
        "--subconverter-url",
        default=os.environ.get("SUBCONVERTER_URL", ""),
        help="custom subconverter URL or template (tried before default sources)",
    )
    parser.add_argument(
        "--emoji-custom",
        default=os.environ.get("EMOJI_CUSTOM", ""),
        help="path to custom emoji rules (default: auto-detect emoji.custom.toml)",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        default=_env_bool("BINARIES_FORCE", False),
        help="download again even if a usable local binary exists",
    )
    parser.add_argument(
        "--retries",
        type=int,
        default=int(os.environ.get("DOWNLOAD_RETRIES", "4")),
        help="maximum retries per download URL after a failure",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=float(os.environ.get("DOWNLOAD_TIMEOUT", "60")),
        help="network timeout in seconds per request",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    if not logging.getLogger().handlers:
        logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")

    args = build_arg_parser().parse_args(argv)
    dest = args.dest.strip()
    script_path = Path(__file__).resolve()
    if script_path.parent.name == "subscribe" and (script_path.parent.parent / "requirements.txt").is_file():
        base_dir = script_path.parent.parent
    else:
        base_dir = Path.cwd()
    mihomo_dir = args.mihomo_dir.strip() or dest or str(base_dir / "clash")
    sub_dir = args.subconverter_dir.strip() or dest or str(base_dir / "subconverter")

    failures: list[str] = []
    if args.only in ("all", "mihomo"):
        try:
            path = ensure_mihomo(
                mihomo_dir=mihomo_dir,
                version=args.mihomo_version,
                mihomo_url=args.mihomo_url,
                gh_proxy=args.gh_proxy,
                proxy=args.proxy,
                retries=args.retries,
                timeout=args.timeout,
                force=args.force,
            )
            print(f"mihomo: {path}")
        except Exception as exc:
            failures.append(f"mihomo: {exc}")

    if args.only in ("all", "subconverter"):
        try:
            path = ensure_subconverter(
                sub_dir=sub_dir,
                version=args.subconverter_version,
                sources=args.subconverter_sources,
                subconverter_url=args.subconverter_url,
                emoji_custom=args.emoji_custom or None,
                gh_proxy=args.gh_proxy,
                proxy=args.proxy,
                retries=args.retries,
                timeout=args.timeout,
                force=args.force,
            )
            print(f"subconverter: {path}")
        except Exception as exc:
            failures.append(f"subconverter: {exc}")

    if failures:
        for item in failures:
            logger.error("%s", item)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
