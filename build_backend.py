from __future__ import annotations

import base64
import csv
import hashlib
import os
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

NAME = "customer_support_agent"
VERSION = "0.1.0"
DIST_INFO = f"{NAME}-{VERSION}.dist-info"


def _metadata() -> str:
    """生成 wheel 的基础 METADATA 内容。"""
    return (
        "Metadata-Version: 2.1\n"
        "Name: customer-support-agent\n"
        "Version: 0.1.0\n"
        "Requires-Python: >=3.10\n"
        "Provides-Extra: dev\n"
    )


def _wheel() -> str:
    """生成 wheel 元信息，声明这是纯 Python 包。"""
    return "Wheel-Version: 1.0\nGenerator: local-build-backend\nRoot-Is-Purelib: true\nTag: py3-none-any\n"


def _write_metadata(metadata_directory: str) -> str:
    """写入构建前的 dist-info 元数据目录。"""
    dist = Path(metadata_directory) / DIST_INFO
    dist.mkdir(parents=True, exist_ok=True)
    (dist / "METADATA").write_text(_metadata(), encoding="utf-8")
    (dist / "WHEEL").write_text(_wheel(), encoding="utf-8")
    (dist / "RECORD").write_text("", encoding="utf-8")
    return DIST_INFO


def get_requires_for_build_wheel(config_settings=None):
    """返回构建 wheel 所需依赖；本地后端不需要额外依赖。"""
    return []


def get_requires_for_build_editable(config_settings=None):
    """返回 editable 构建依赖；本地后端不需要额外依赖。"""
    return []


def prepare_metadata_for_build_wheel(metadata_directory, config_settings=None):
    """为标准 wheel 构建准备元数据。"""
    return _write_metadata(metadata_directory)


def prepare_metadata_for_build_editable(metadata_directory, config_settings=None):
    """为 editable wheel 构建准备元数据。"""
    return _write_metadata(metadata_directory)


def build_wheel(wheel_directory, config_settings=None, metadata_directory=None):
    """构建标准 wheel 包。"""
    return _build(wheel_directory)


def build_editable(wheel_directory, config_settings=None, metadata_directory=None):
    """构建 editable wheel 包。"""
    return _build(wheel_directory, editable=True)


def _record_line(path: str, data: bytes) -> list[str]:
    """为 RECORD 文件生成单个文件的哈希、路径和大小记录。"""
    digest = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(b"=").decode()
    return [path, f"sha256={digest}", str(len(data))]


def _build(wheel_directory: str, editable: bool = False) -> str:
    """执行实际打包逻辑：收集文件、写入 wheel 并生成 RECORD。"""
    root = Path.cwd().resolve()
    wheel_name = f"{NAME}-{VERSION}-py3-none-any.whl"
    wheel_path = Path(wheel_directory) / wheel_name
    records: list[list[str]] = []
    with ZipFile(wheel_path, "w", ZIP_DEFLATED) as zf:
        files = {
            f"{DIST_INFO}/METADATA": _metadata().encode(),
            f"{DIST_INFO}/WHEEL": _wheel().encode(),
        }
        if editable:
            # 关键点：editable 模式写入 .pth 指向源码根目录，便于本地开发。
            files[f"{NAME}.pth"] = f"{root}\n".encode()
        else:
            # 关键点：标准模式把源码和轻量兼容包一起打进 wheel。
            for package in ["src", "fastapi", "pydantic"]:
                for file in (root / package).rglob("*.py"):
                    arc = str(file.relative_to(root))
                    files[arc] = file.read_bytes()
        for arc, data in files.items():
            zf.writestr(arc, data)
            records.append(_record_line(arc, data))
        record_path = f"{DIST_INFO}/RECORD"
        records.append([record_path, "", ""])
        record_text = _render_record(records)
        zf.writestr(record_path, record_text.encode())
    return wheel_name


def _render_record(records: list[list[str]]) -> str:
    """把 RECORD 条目渲染为 CSV 文本。"""
    from io import StringIO

    buffer = StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerows(records)
    return buffer.getvalue()
