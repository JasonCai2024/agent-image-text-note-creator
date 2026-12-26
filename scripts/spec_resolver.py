#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Specification Resolver for Image-Text Note Creator Agent (agent-image-text-note-creator).
Dynamically resolves the latest version of creation specifications in:
E:\\BaiduSyncdisk\\WorkSpace\\社交媒体\\创作规范\\
Uses semantic version parsing (e.g., v4.11 > v4.7, v2.15 > v2.2) to guarantee
referencing the newest standard without breaking on version bumps.

Usage:
  python spec_resolver.py [--key 3.1] [--all]
"""

import re
import sys
import argparse
from pathlib import Path

SPEC_DIR = Path(r"E:\BaiduSyncdisk\WorkSpace\社交媒体\创作规范")

SPEC_PREFIX_MAP = {
    "3.0": ("3.0 长文图文笔记全流程生产SOP", "3.0 微信公众号图文笔记全流程生产SOP"),
    "3.1": ("3.1 长文图文笔记写作规范", "3.1 微信公众号图文笔记写作规范", "3.1 图文笔记写作规范"),
    "3.2": ("3.2 长文图文笔记配图规范", "3.2 微信公众号图文笔记配图规范", "3.2 图文笔记配图规范"),
    "3.3": "3.3 小红书图文笔记写作与配图规范",
    "3.4": "3.4 微信公众号排版样式与视觉门禁规范",
    "3.5": "3.5 微信公众号长文审稿规范",
    "1.0": "1.0 业务体系与个人品牌战略",
    "1.1": "1.1 账号定位与内容运营规范",
    "1.2": "1.2 短视频选题与内容矩阵运营规范",
    "1.3": "1.3 AI 助理入门卡",
    "5": "5. 工具类教程写作规范",
}


def parse_version_tuple(filename: str) -> tuple:
    """Extract version numbers like 'v4.11' -> (4, 11), 'v4.7' -> (4, 7)."""
    m = re.search(r"_v?(\d+(?:\.\d+)+)", filename)
    if m:
        parts = m.group(1).split(".")
        try:
            return tuple(int(x) for x in parts)
        except ValueError:
            pass
    m_single = re.search(r"_v?(\d+)", filename)
    if m_single:
        try:
            return (int(m_single.group(1)), 0)
        except ValueError:
            pass
    return (0, 0)


def resolve_spec(prefix_or_key: str, spec_dir: Path = SPEC_DIR) -> Path | None:
    """
    Find the newest version of a specification by prefix or key.
    Scans spec_dir and subdirectories (e.g. 图文笔记创作), automatically ignoring backup directories.
    E.g., resolve_spec('3.1') -> Path('.../图文笔记创作/3.1 图文笔记写作规范_v4.8.md')
    """
    prefix = SPEC_PREFIX_MAP.get(prefix_or_key, prefix_or_key)
    if not spec_dir.exists():
        return None

    candidates = []
    for f in spec_dir.rglob("*.md"):
        # Exclude any file inside backup or 待迁移 directories, or with backup/副本 in filename
        if any(part.lower() in ("backup", "待迁移") for part in f.parts):
            continue
        if re.search(r"副本|backup", f.name, re.IGNORECASE):
            continue
        if f.name.startswith(prefix):
            ver = parse_version_tuple(f.name)
            candidates.append((ver, f.stat().st_mtime, f))

    if not candidates:
        return None

    # Sort descending by semantic version tuple, then by mtime
    candidates.sort(key=lambda x: (x[0], x[1]), reverse=True)
    return candidates[0][2]


def resolve_all_specs(spec_dir: Path = SPEC_DIR) -> dict[str, Path | None]:
    """Resolve all known core specifications to their latest files."""
    return {k: resolve_spec(k, spec_dir) for k in SPEC_PREFIX_MAP}


def main():
    parser = argparse.ArgumentParser(description="Resolve latest creation specification files for Note Creator Agent")
    parser.add_argument("--key", default="", help="Spec key (e.g. 3.1, 3.2, 1.0, 1.1, 1.2, 1.3, 5)")
    parser.add_argument("--all", action="store_true", help="Print all resolved specs")
    parser.add_argument("--dir", default=str(SPEC_DIR), help="Specification directory")
    args = parser.parse_args()

    sdir = Path(args.dir)
    if args.key:
        res = resolve_spec(args.key, sdir)
        if res:
            print(f"[{args.key}] Latest: {res.name}")
            print(f"       Path: {res.resolve()}")
            return 0
        else:
            print(f"Error: Specification for '{args.key}' not found in {sdir}", file=sys.stderr)
            return 1

    print("=" * 72)
    print("📚 图文笔记创作规范动态版本解析 (Dynamic Spec Resolver)")
    print(f"📁 规范目录: {sdir}")
    print("=" * 72)
    all_res = resolve_all_specs(sdir)
    for k, p in all_res.items():
        k_str = f"[{k}]".ljust(6)
        if p:
            print(f"{k_str} -> {p.name}")
        else:
            print(f"{k_str} -> [NOT FOUND]")
    print("=" * 72)
    return 0


if __name__ == "__main__":
    sys.exit(main())
