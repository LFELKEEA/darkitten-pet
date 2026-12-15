from __future__ import annotations

"""SnowLuma 发行包：查询最新版本、下载、校验、就地更新。

更新策略：
- 只替换发行文件，保留 config/、data/、logs/、launch.log 等用户数据；
- 旧文件先备份到 <实例>/.snowluma-backup/<时间戳>/，失败可以手工回滚；
- 运行中的实例不能更新，调用方要先停止进程。
"""

import hashlib
import json
import os
import re
import shutil
import time
import urllib.error
import urllib.request
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

GITHUB_REPO = "XingYunStar/snowluma"
API_URL = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
PAGE_URL = f"https://github.com/{GITHUB_REPO}/releases"

# 与 SnowLuma 自带更新器一致的镜像前缀；值为空表示 GitHub 直连。
MIRRORS = (
    "https://gh-proxy.org",
    "https://gh.noki.icu",
    "https://cors.isteed.cc",
    "https://githubproxy.gohj99.site",
    "https://github.xxlab.tech",
)

KEEP_NAMES = {
    "config",
    "data",
    "logs",
    "launch.log",
    "launch-err.log",
    "node.exe",  # 旧发行清单通常不含它，这里再保险一次
}

_UA = "LFELKEEA-SnowLuma-Manager/1.0"


class UpdateError(Exception):
    """更新流程失败。"""


@dataclass
class Asset:
    name: str
    url: str
    size: int = 0


@dataclass
class Release:
    tag: str
    version: str
    page: str
    notes: str = ""
    assets: list[Asset] = field(default_factory=list)

    def find(self, name: str) -> Asset | None:
        for asset in self.assets:
            if asset.name == name:
                return asset
        return None

    def edition_name(self, edition: str, arch: str = "x64") -> str:
        suffix = "-lite" if edition == "lite" else ""
        return f"SnowLuma-v{self.version}-win-{arch}{suffix}.zip"


def parse_version(text: str) -> tuple[int, ...]:
    numbers = re.findall(r"\d+", str(text or ""))
    return tuple(int(item) for item in numbers[:4]) or (0,)


def is_newer(candidate: str, current: str) -> bool:
    return parse_version(candidate) > parse_version(current)


def _read_json_url(url: str, timeout: float = 15.0) -> dict:
    request = urllib.request.Request(url, headers={"User-Agent": _UA, "Accept": "application/json"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        raw = response.read()
    data = json.loads(raw.decode("utf-8", errors="replace"))
    return data if isinstance(data, dict) else {}


def _candidate_urls(url: str, mirror: str) -> list[str]:
    """mirror=auto 时直连优先，再逐个镜像回退。"""
    if mirror and mirror not in ("auto", "direct"):
        return [f"{mirror.rstrip('/')}/{url}"]
    if mirror == "direct":
        return [url]
    return [url] + [f"{prefix}/{url}" for prefix in MIRRORS]


def fetch_latest_release(mirror: str = "auto", timeout: float = 15.0) -> Release:
    """查询 GitHub 最新 Release。网络失败时抛 UpdateError。"""
    errors: list[str] = []
    for url in _candidate_urls(API_URL, mirror):
        try:
            data = _read_json_url(url, timeout=timeout)
        except (urllib.error.URLError, OSError, ValueError) as exc:
            errors.append(f"{url}: {exc}")
            continue
        tag = str(data.get("tag_name") or "").strip()
        if not tag:
            errors.append(f"{url}: 没有 tag_name")
            continue
        assets: list[Asset] = []
        for item in data.get("assets") or []:
            if not isinstance(item, dict):
                continue
            name = str(item.get("name") or "")
            link = str(item.get("browser_download_url") or "")
            if name and link:
                try:
                    size = int(item.get("size") or 0)
                except (TypeError, ValueError):
                    size = 0
                assets.append(Asset(name=name, url=link, size=size))
        return Release(
            tag=tag,
            version=tag.lstrip("vV"),
            page=str(data.get("html_url") or PAGE_URL),
            notes=str(data.get("body") or ""),
            assets=assets,
        )
    raise UpdateError("查询最新版本失败：" + (errors[-1] if errors else "未知错误"))


def _download_to(url: str, target: Path, mirror: str, progress=None, timeout: float = 60.0) -> Path:
    """依次尝试直连/镜像，成功后返回目标路径。"""
    target.parent.mkdir(parents=True, exist_ok=True)
    errors: list[str] = []
    for candidate in _candidate_urls(url, mirror):
        part = target.with_suffix(target.suffix + ".part")
        try:
            request = urllib.request.Request(candidate, headers={"User-Agent": _UA})
            with urllib.request.urlopen(request, timeout=timeout) as response:
                total = 0
                try:
                    total = int(response.headers.get("Content-Length") or 0)
                except (TypeError, ValueError):
                    total = 0
                done = 0
                with part.open("wb") as stream:
                    while True:
                        chunk = response.read(256 * 1024)
                        if not chunk:
                            break
                        stream.write(chunk)
                        done += len(chunk)
                        if progress is not None:
                            try:
                                progress(done, total)
                            except Exception:
                                pass
            if part.stat().st_size <= 0:
                raise OSError("下载到了空文件")
            part.replace(target)
            return target
        except (urllib.error.URLError, OSError) as exc:
            errors.append(f"{candidate}: {exc}")
            try:
                part.unlink(missing_ok=True)
            except OSError:
                pass
            continue
    raise UpdateError("下载失败：" + (errors[-1] if errors else "未知错误"))


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def parse_checksums(text: str) -> dict[str, str]:
    result: dict[str, str] = {}
    for line in str(text or "").splitlines():
        parts = line.split()
        if len(parts) >= 2 and re.fullmatch(r"[0-9a-fA-F]{64}", parts[0]):
            result[parts[-1].lstrip("*")] = parts[0].lower()
    return result


def expected_sha256(release: Release, filename: str, mirror: str = "auto") -> str:
    asset = release.find("checksums.sha256")
    if asset is None:
        return ""
    try:
        text = _download_text(asset.url, mirror)
    except UpdateError:
        return ""
    return parse_checksums(text).get(filename, "")


def _download_text(url: str, mirror: str, timeout: float = 15.0) -> str:
    errors: list[str] = []
    for candidate in _candidate_urls(url, mirror):
        try:
            request = urllib.request.Request(candidate, headers={"User-Agent": _UA})
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return response.read().decode("utf-8", errors="replace")
        except (urllib.error.URLError, OSError) as exc:
            errors.append(f"{candidate}: {exc}")
            continue
    raise UpdateError("下载校验文件失败：" + (errors[-1] if errors else "未知错误"))


def download_release(
    release: Release,
    edition: str,
    target_dir: Path,
    mirror: str = "auto",
    progress=None,
) -> Path:
    """下载指定版本与版本的发行包，并做 SHA-256 校验。"""
    filename = release.edition_name(edition)
    asset = release.find(filename)
    if asset is None:
        raise UpdateError(f"这个版本没有提供 {filename}")
    target = Path(target_dir) / filename
    expected = expected_sha256(release, filename, mirror)
    attempts = 0
    while attempts < max(1, 3 if expected else 1):
        attempts += 1
        _download_to(asset.url, target, mirror, progress=progress)
        if not expected:
            return target
        actual = sha256_file(target)
        if actual == expected:
            return target
        try:
            target.unlink()
        except OSError:
            pass
    raise UpdateError(f"SHA-256 校验失败：期望 {expected[:12]}…，请换一个下载源重试")


# ---------- 安装 ----------


def _safe_zip_members(archive: zipfile.ZipFile) -> list[zipfile.ZipInfo]:
    members: list[zipfile.ZipInfo] = []
    for info in archive.infolist():
        name = info.filename.replace("\\", "/")
        if name.startswith("/") or re.match(r"^[A-Za-z]:", name) or ".." in name.split("/"):
            raise UpdateError(f"发行包里有不安全的路径：{info.filename}")
        if name.endswith("/"):
            continue
        members.append(info)
    return members


def _detect_root(members: list[zipfile.ZipInfo]) -> str:
    """如果压缩包所有文件都在同一个顶层目录里，返回该前缀。"""
    tops = {info.filename.replace("\\", "/").split("/", 1)[0] for info in members}
    if len(tops) == 1:
        top = next(iter(tops))
        if all("/" in info.filename.replace("\\", "/") for info in members):
            return top + "/"
    return ""


def read_package_version(package: Path) -> str:
    """读发行包里的 release.json 版本。"""
    try:
        with zipfile.ZipFile(package) as archive:
            members = _safe_zip_members(archive)
            root = _detect_root(members)
            for name in (root + "release.json", root + "package.json"):
                try:
                    with archive.open(name) as stream:
                        data = json.loads(stream.read().decode("utf-8", errors="replace"))
                    version = str(data.get("version") or "").strip()
                    if version:
                        return version
                except KeyError:
                    continue
    except (OSError, zipfile.BadZipFile, ValueError):
        return ""
    return ""


def _old_release_entries(instance: Path) -> list[str]:
    for name in ("release.json", "package.json"):
        try:
            data = json.loads((instance / name).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        entries = data.get("entries")
        if isinstance(entries, list):
            return [str(item) for item in entries if str(item).strip()]
    return []


def _inside(base: Path, target: Path) -> bool:
    try:
        target.resolve().relative_to(base.resolve())
        return True
    except (ValueError, OSError):
        return False


def install_package(
    instance: Path,
    package: Path,
    backup: bool = True,
    progress=None,
) -> dict:
    """把发行包就地安装到实例目录，保留用户数据。

    返回 {"from_version", "to_version", "backup_dir", "removed", "copied"}。
    """
    instance = Path(instance).resolve()
    package = Path(package)
    if not instance.is_dir():
        raise UpdateError("实例目录不存在")
    if not zipfile.is_zipfile(package):
        raise UpdateError("发行包不是有效的 zip")

    temp_dir = instance.parent / (instance.name + ".update-tmp")
    if temp_dir.exists():
        shutil.rmtree(temp_dir, ignore_errors=True)
    temp_dir.mkdir(parents=True, exist_ok=True)

    try:
        with zipfile.ZipFile(package) as archive:
            members = _safe_zip_members(archive)
            if not members:
                raise UpdateError("发行包是空的")
            root = _detect_root(members)
            archive.extractall(temp_dir)
            source = temp_dir / root if root else temp_dir
            if not (source / "index.mjs").is_file():
                raise UpdateError("发行包里没有 index.mjs，不是 SnowLuma 完整包")
            if progress is not None:
                try:
                    progress("解压完成，开始替换文件", 0)
                except Exception:
                    pass

            from_version = ""
            try:
                data = json.loads((instance / "release.json").read_text(encoding="utf-8"))
                from_version = str(data.get("version") or "")
            except (OSError, ValueError):
                pass
            to_version = ""
            try:
                data = json.loads((source / "release.json").read_text(encoding="utf-8"))
                to_version = str(data.get("version") or "")
            except (OSError, ValueError):
                pass

            new_names = set()
            for item in source.iterdir():
                new_names.add(item.name)

            stamp = time.strftime("%Y%m%d-%H%M%S")
            backup_dir = instance / ".snowluma-backup" / stamp
            removed: list[str] = []
            copied: list[str] = []

            # 1) 备份并删除旧的发行文件（只删旧 release.json 明确列出的项）。
            old_entries = _old_release_entries(instance)
            for name in old_entries:
                if name in KEEP_NAMES:
                    continue
                target = instance / name
                if not _inside(instance, target):
                    continue
                if not target.exists():
                    continue
                if backup:
                    backup_dir.mkdir(parents=True, exist_ok=True)
                    try:
                        if target.is_dir():
                            shutil.copytree(target, backup_dir / name, dirs_exist_ok=True)
                        else:
                            shutil.copy2(target, backup_dir / name)
                    except OSError:
                        pass
                try:
                    if target.is_dir():
                        shutil.rmtree(target)
                    else:
                        target.unlink()
                except OSError as exc:
                    raise UpdateError(f"无法删除旧文件 {name}：{exc}（实例还在运行？）") from exc
                removed.append(name)

            # 2) 复制新文件，跳过用户数据。
            items = [item for item in source.iterdir() if item.name not in KEEP_NAMES]
            for index, item in enumerate(items, 1):
                target = instance / item.name
                if not _inside(instance, target):
                    continue
                if item.is_dir():
                    shutil.copytree(item, target, dirs_exist_ok=True)
                else:
                    shutil.copy2(item, target)
                copied.append(item.name)
                if progress is not None:
                    try:
                        progress(f"替换 {item.name}", int(index * 100 / max(1, len(items))))
                    except Exception:
                        pass

            return {
                "from_version": from_version,
                "to_version": to_version,
                "backup_dir": str(backup_dir) if backup_dir.exists() else "",
                "removed": removed,
                "copied": copied,
            }
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)


def extract_new(target: Path, package: Path, progress=None) -> None:
    """把发行包解压到一个新目录（首次下载安装）。"""
    target = Path(target)
    if not zipfile.is_zipfile(package):
        raise UpdateError("发行包不是有效的 zip")
    if target.exists():
        try:
            if any(target.iterdir()):
                raise UpdateError("目标目录已存在且不为空，请先移除旧内容")
        except OSError as exc:
            raise UpdateError(f"无法读取目标目录：{exc}") from exc
    temp = target.with_name(target.name + ".new-tmp")
    shutil.rmtree(temp, ignore_errors=True)
    temp.mkdir(parents=True, exist_ok=True)
    try:
        with zipfile.ZipFile(package) as archive:
            members = _safe_zip_members(archive)
            if not members:
                raise UpdateError("发行包是空的")
            root = _detect_root(members)
            archive.extractall(temp)
            source = temp / root if root else temp
            if not (source / "index.mjs").is_file():
                raise UpdateError("发行包里没有 index.mjs，不是 SnowLuma 完整包")
            if progress is not None:
                try:
                    progress("解压完成", 100)
                except Exception:
                    pass
            if target.exists():
                target.rmdir()
            shutil.move(str(source), str(target))
    finally:
        shutil.rmtree(temp, ignore_errors=True)


def clean_old_packages(target_dir: Path, keep: Path | None = None) -> None:
    """清理下载目录里旧的 SnowLuma 发行包。"""
    try:
        files = list(Path(target_dir).glob("SnowLuma-v*-win-*.zip"))
    except OSError:
        return
    if keep is not None:
        files = [item for item in files if item.resolve() != Path(keep).resolve()]
    for item in files:
        try:
            item.unlink()
        except OSError:
            pass
