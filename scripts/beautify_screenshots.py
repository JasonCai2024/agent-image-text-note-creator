#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Batch Screenshot Beautifier for Image-Text Note Creator Agent
(agent-image-text-note-creator/scripts/beautify_screenshots.py)

将裸截图一键批量美化为高质感图文笔记卡片配图（留白柔和渐变底板 + 抗锯齿圆角 + 双层悬浮投影 + 自适应细描边），
并严格执行零损备份与幂等重跑机制：
  - 首次运行时自动将原裸图无损备份至 `<项目目录>/backup/attachments_raw/`
  - 每次美化始终以 `backup/attachments_raw/` 中的原始裸图为输入，绝不叠加套壳
  - 支持 `--restore` 一键还原全部原裸图

Usage:
  python beautify_screenshots.py "<图文项目目录>" [--style clean|tech|warm]
  python beautify_screenshots.py "<图文项目目录>" --restore
"""

import argparse
import re
import shutil
import sys
from pathlib import Path
from typing import List, Optional, Tuple

NON_SCREENSHOT_PATTERNS = (
    r"^cover",
    r"封面",
    r"story",
    r"故事",
    r"插画",
    r"对比图",
    r"chart",
    r"diagram",
    r"架构图",
    r"流程图",
    r"svg",
    r"白板",
    r"手绘",
    r"水彩",
    r"示意图",
    r"概念图",
)


def is_warm_whiteboard_card(file_path: Path) -> bool:
    """Detect hand-drawn whiteboard watercolor cards by their signature warm cotton-paper corners (#faf5ea / #fcf8ef)."""
    try:
        with Image.open(file_path) as im:
            rgb = im.convert("RGB")
            w, h = rgb.size
            if w < 100 or h < 100:
                return False
            corners = [
                rgb.getpixel((6, 6)),
                rgb.getpixel((w - 7, 6)),
                rgb.getpixel((6, h - 7)),
                rgb.getpixel((w - 7, h - 7)),
            ]
            # Warm cotton paper sits around R:242-255, G:234-250, B:216-242 with R > G > B
            warm_hits = 0
            for r, g, b in corners:
                if 240 <= r <= 255 and 232 <= g <= 252 and 214 <= b <= 242 and (r - b) >= 8:
                    warm_hits += 1
            return warm_hits >= 3
    except Exception:
        return False


def is_excluded_non_screenshot(file_path: Path, svg_stems: set) -> Optional[str]:
    """严格隔离非截图资产（SVG 及同名渲染 PNG、手绘白板水彩图、封面图、故事图、插画、数据图表），绝不误套壳。"""
    if file_path.suffix.lower() == ".svg":
        return "SVG矢量图"
    if file_path.stem.lower() in svg_stems:
        return "SVG同名渲染PNG"
    name_low = file_path.stem.lower()
    for pat in NON_SCREENSHOT_PATTERNS:
        if re.search(pat, name_low, re.IGNORECASE):
            return f"非截图资产({pat})"
    if is_warm_whiteboard_card(file_path):
        return "手绘白板水彩图(暖棉纸底板特征)"
    return None

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

STYLES = {
    "clean": {
        "desc": "极简高级冷灰底板（Notion / Linear 科技文档质感，百搭白底飞书与深浅 Obsidian）",
        "c_tl": (246, 248, 251),   # #F6F8FB
        "c_mid": (235, 240, 246),  # #EBF0F6
        "c_br": (222, 229, 238),   # #DEE5EE
        "outer_border": (148, 163, 184, 58),
    },
    "tech": {
        "desc": "柔和科技蓝绿微渐变底板（AI 工具教程氛围感，低饱和不抢眼）",
        "c_tl": (224, 242, 254),   # #E0F2FE
        "c_mid": (238, 242, 255),  # #EEF2FF
        "c_br": (232, 248, 242),   # #E8F8F2
        "outer_border": (147, 197, 253, 72),
    },
    "warm": {
        "desc": "温润浅米纸感底板（柔和阅读感，适合经验分享与随笔）",
        "c_tl": (250, 248, 244),   # #FAF8F4
        "c_mid": (244, 240, 233),  # #F4F0E9
        "c_br": (236, 230, 220),   # #ECE6DC
        "outer_border": (180, 168, 152, 60),
    },
}


def make_diagonal_gradient(width: int, height: int, c_tl: Tuple[int, int, int], c_mid: Tuple[int, int, int], c_br: Tuple[int, int, int]) -> Image.Image:
    """Create a smooth 3-stop diagonal gradient RGBA image."""
    xs = np.linspace(0.0, 1.0, width, dtype=np.float32)[None, :]
    ys = np.linspace(0.0, 1.0, height, dtype=np.float32)[:, None]
    t = 0.55 * xs + 0.45 * ys  # diagonal progress [0, 1]

    c0 = np.array(c_tl, dtype=np.float32)
    c1 = np.array(c_mid, dtype=np.float32)
    c2 = np.array(c_br, dtype=np.float32)

    low_mask = t <= 0.5
    t_low = np.clip(t * 2.0, 0.0, 1.0)[..., None]
    t_high = np.clip((t - 0.5) * 2.0, 0.0, 1.0)[..., None]

    grad_low = c0 * (1.0 - t_low) + c1 * t_low
    grad_high = c1 * (1.0 - t_high) + c2 * t_high
    rgb = np.where(low_mask[..., None], grad_low, grad_high).astype(np.uint8)

    alpha = np.full((height, width, 1), 255, dtype=np.uint8)
    rgba = np.concatenate([rgb, alpha], axis=2)
    return Image.fromarray(rgba, mode="RGBA")


def make_rounded_mask(size: Tuple[int, int], radius: int, scale: int = 4) -> Image.Image:
    """4x supersampled anti-aliased rounded rectangle mask."""
    w, h = size
    mask_hi = Image.new("L", (w * scale, h * scale), 0)
    draw = ImageDraw.Draw(mask_hi)
    draw.rounded_rectangle(
        [0, 0, w * scale - 1, h * scale - 1],
        radius=radius * scale,
        fill=255,
    )
    return mask_hi.resize((w, h), Image.Resampling.LANCZOS)


def is_dark_image(im: Image.Image) -> bool:
    """Detect whether the screenshot edges are dark (for choosing optimal 1px border color)."""
    rgb = im.convert("RGB").resize((64, 64), Image.Resampling.BILINEAR)
    arr = np.asarray(rgb, dtype=np.float32)
    border = np.concatenate([arr[0, :], arr[-1, :], arr[:, 0], arr[:, -1]], axis=0)
    lum = (0.299 * border[:, 0] + 0.587 * border[:, 1] + 0.114 * border[:, 2]).mean()
    return lum < 110.0


def beautify_image(src_path: Path, dst_path: Path, style_name: str = "clean") -> None:
    cfg = STYLES[style_name]
    with Image.open(src_path) as raw:
        im = raw.convert("RGBA")

    w, h = im.size
    min_dim = min(w, h)
    max_dim = max(w, h)

    # Proportional spacing (sleek half-width frame), corner radius, and shadow parameters
    pad_x = max(14, min(30, int(round(max_dim * 0.018))))
    pad_top = max(13, min(27, int(round(max_dim * 0.016))))
    pad_bottom = max(17, min(34, int(round(max_dim * 0.021))))
    inner_radius = max(8, min(14, int(round(min_dim * 0.016))))
    outer_radius = inner_radius + 4

    canvas_w = w + pad_x * 2
    canvas_h = h + pad_top + pad_bottom

    # 1. Backdrop with diagonal gradient & rounded outer card shape
    backdrop = make_diagonal_gradient(canvas_w, canvas_h, cfg["c_tl"], cfg["c_mid"], cfg["c_br"])
    outer_mask = make_rounded_mask((canvas_w, canvas_h), outer_radius)
    canvas = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))
    canvas.paste(backdrop, (0, 0), outer_mask)

    # Subtle outer border so card edge is crisp on white Feishu docs
    outer_border_layer = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))
    ob_draw = ImageDraw.Draw(outer_border_layer)
    ob_draw.rounded_rectangle(
        [0, 0, canvas_w - 1, canvas_h - 1],
        radius=outer_radius,
        outline=cfg["outer_border"],
        width=1,
    )
    canvas = Image.alpha_composite(canvas, outer_border_layer)

    # 2. Two-layer soft elevation drop shadow (matched to sleeker padding)
    blur_wide = max(8, min(16, int(round(max_dim * 0.010))))
    blur_tight = max(3, min(6, int(round(max_dim * 0.004))))
    offset_y_wide = max(4, min(8, int(round(max_dim * 0.005))))
    offset_y_tight = max(1, min(3, int(round(max_dim * 0.002))))

    shadow_wide = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))
    sw_draw = ImageDraw.Draw(shadow_wide)
    sw_draw.rounded_rectangle(
        [pad_x, pad_top + offset_y_wide, pad_x + w - 1, pad_top + h - 1 + offset_y_wide],
        radius=inner_radius,
        fill=(15, 23, 42, 42),
    )
    shadow_wide = shadow_wide.filter(ImageFilter.GaussianBlur(blur_wide))

    shadow_tight = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))
    st_draw = ImageDraw.Draw(shadow_tight)
    st_draw.rounded_rectangle(
        [pad_x, pad_top + offset_y_tight, pad_x + w - 1, pad_top + h - 1 + offset_y_tight],
        radius=inner_radius,
        fill=(15, 23, 42, 34),
    )
    shadow_tight = shadow_tight.filter(ImageFilter.GaussianBlur(blur_tight))

    # Clip shadows inside outer rounded card so corners stay spotless
    shadow_combined = Image.alpha_composite(shadow_wide, shadow_tight)
    shadow_clipped = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))
    shadow_clipped.paste(shadow_combined, (0, 0), outer_mask)
    canvas = Image.alpha_composite(canvas, shadow_clipped)

    # 3. Rounded screenshot placed onto canvas
    inner_mask = make_rounded_mask((w, h), inner_radius)
    rounded_im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    rounded_im.paste(im, (0, 0), inner_mask)

    # Crisp 1px adaptive frame around the screenshot window
    border_color = (255, 255, 255, 36) if is_dark_image(im) else (15, 23, 42, 26)
    border_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    b_draw = ImageDraw.Draw(border_layer)
    b_draw.rounded_rectangle(
        [0, 0, w - 1, h - 1],
        radius=inner_radius,
        outline=border_color,
        width=1,
    )
    rounded_im = Image.alpha_composite(rounded_im, border_layer)

    canvas.alpha_composite(rounded_im, dest=(pad_x, pad_top))

    dst_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(dst_path, format="PNG", optimize=True)


def process_project(
    project_dir: Path,
    style: str = "clean",
    restore: bool = False,
    only_files: Optional[List[str]] = None,
) -> None:
    if project_dir.name.lower() == "attachments":
        att_dir = project_dir
        note_dir = project_dir.parent
    else:
        note_dir = project_dir
        att_dir = note_dir / "attachments"

    if not att_dir.exists():
        print(f"错误: 未找到附件目录 {att_dir}")
        sys.exit(1)

    raw_backup_dir = note_dir / "backup" / "attachments_raw"

    if restore:
        if not raw_backup_dir.exists():
            print(f"错误: 未找到原图备份目录 {raw_backup_dir}")
            sys.exit(1)
        count = 0
        for raw_f in sorted(raw_backup_dir.iterdir()):
            if raw_f.is_file() and raw_f.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp"):
                shutil.copy2(raw_f, att_dir / raw_f.name)
                count += 1
        print(f"已从 {raw_backup_dir} 还原 {count} 张原始裸图至 {att_dir}")
        return

    raw_backup_dir.mkdir(parents=True, exist_ok=True)
    svg_stems = {f.stem.lower() for f in att_dir.iterdir() if f.is_file() and f.suffix.lower() == ".svg"}
    only_set = {name.strip() for name in (only_files or []) if name.strip()}

    targets = []
    skipped = []
    for f in sorted(att_dir.iterdir()):
        if not f.is_file() or f.suffix.lower() not in (".png", ".jpg", ".jpeg", ".webp"):
            continue
        if only_set and f.name not in only_set:
            continue
        reason = is_excluded_non_screenshot(f, svg_stems)
        if reason and not only_set:
            skipped.append((f.name, reason))
            continue
        targets.append(f)

    if skipped:
        print("已自动跳过非截图资产（仅美化真实软件/网页截图）：")
        for s_name, s_reason in skipped:
            print(f"  [SKIP] {s_name} ({s_reason})")

    if not targets:
        print(f"目录 {att_dir} 下未发现可美化的截图文件。")
        return

    for f in targets:
        raw_copy = raw_backup_dir / f.name
        if not raw_copy.exists():
            shutil.copy2(f, raw_copy)
        out_path = att_dir / f.name
        beautify_image(raw_copy, out_path, style_name=style)
        print(f"  [OK] {f.name} -> style={style}")

    print(f"\n完成！共美化 {len(targets)} 张真实截图（风格: {style}）。")
    print(f"原始裸图已安全保留在: {raw_backup_dir}")


def main():
    parser = argparse.ArgumentParser(description="Batch beautify real tutorial screenshots (excludes SVG, covers, story illustrations, and charts).")
    parser.add_argument("project_dir", help="Note project directory or its attachments/ folder")
    parser.add_argument("--style", choices=list(STYLES.keys()), default="clean", help="Backdrop style preset (default: clean)")
    parser.add_argument("--files", nargs="*", help="Optional explicit list of screenshot filenames to beautify")
    parser.add_argument("--restore", action="store_true", help="Restore original raw screenshots from backup/attachments_raw")
    args = parser.parse_args()

    process_project(Path(args.project_dir), style=args.style, restore=args.restore, only_files=args.files)


if __name__ == "__main__":
    main()
