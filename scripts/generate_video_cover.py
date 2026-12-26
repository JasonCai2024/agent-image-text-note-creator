# -*- coding: utf-8 -*-
"""
视频高清发布封面生成器 (Video Cover Generator)
归属于: 图文笔记全流程创制专家 (agent-image-text-note-creator)
设计风格: 白底科技卡牌 + 对称无图标电路走线 + 纯净无字幕原片抽帧 + 黑体高对比居中排版 (16:9 1080P)
"""

import os
import sys
import argparse
import subprocess
import pathlib
from typing import Optional, Tuple
from PIL import Image, ImageDraw, ImageFont, ImageFilter

# Windows 控制台编码保护
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

CURRENT_DIR = pathlib.Path(__file__).resolve().parent
AGENT_ROOT = CURRENT_DIR.parent
DEFAULT_BANNER_PATH = AGENT_ROOT / "assets" / "templates" / "clean_tech_banner_1920.png"

# Windows 常用字体路径
WINDOWS_FONT_DIR = pathlib.Path(r"C:\Windows\Fonts")


def get_best_font(is_english_only: bool, size: int) -> ImageFont.FreeTypeFont:
    """自动获取最佳粗体字体（优先 Arial Black / 微软雅黑粗体）"""
    candidates = []
    if is_english_only:
        candidates = [
            WINDOWS_FONT_DIR / "ariblk.ttf",     # Arial Black
            WINDOWS_FONT_DIR / "impact.ttf",     # Impact
            WINDOWS_FONT_DIR / "msyhbd.ttc",     # Microsoft YaHei Bold
            WINDOWS_FONT_DIR / "simhei.ttf",     # SimHei
        ]
    else:
        candidates = [
            WINDOWS_FONT_DIR / "msyhbd.ttc",     # Microsoft YaHei Bold
            WINDOWS_FONT_DIR / "simhei.ttf",     # SimHei
            WINDOWS_FONT_DIR / "msyh.ttc",       # Microsoft YaHei Regular
        ]

    for p in candidates:
        if p.exists():
            try:
                return ImageFont.truetype(str(p), size=size)
            except Exception:
                continue

    # Fallback to default
    return ImageFont.load_default()


def extract_video_frame(video_path: pathlib.Path, timestamp: str, out_frame_path: pathlib.Path) -> bool:
    """通过 ffmpeg 提取指定时间戳的高清无损视频帧"""
    cmd = [
        "ffmpeg", "-y",
        "-ss", timestamp,
        "-i", str(video_path),
        "-vframes", "1",
        str(out_frame_path)
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, errors="ignore")
    return res.returncode == 0 and out_frame_path.exists() and out_frame_path.stat().st_size > 0


def generate_cover(
    video_path: Optional[str] = None,
    bg_image_path: Optional[str] = None,
    output_path: Optional[str] = None,
    line1: str = "Your Prompts Kinda Suck",
    line2: str = "为什么你写的提示词都不太行？",
    timestamp: str = "00:00:18.5",
    banner_path: Optional[str] = None,
    shift_y: int = 250,
    banner_h: int = 280,
    line1_size: int = 68,
    line2_size: int = 60,
    temp_dir: Optional[str] = None
) -> pathlib.Path:
    """生成 1920x1080 标准高清视频封面"""
    # 1. 确定底图来源
    temp_frame: Optional[pathlib.Path] = None
    if bg_image_path:
        raw_bg_path = pathlib.Path(bg_image_path).resolve()
        if not raw_bg_path.exists():
            raise FileNotFoundError(f"背景图片文件不存在: {raw_bg_path}")
    elif video_path:
        v_path = pathlib.Path(video_path).resolve()
        if not v_path.exists():
            raise FileNotFoundError(f"视频文件不存在: {v_path}")

        # 临时提取帧
        t_dir = pathlib.Path(temp_dir) if temp_dir else v_path.parent
        temp_frame = t_dir / f"temp_cover_frame_{pathlib.Path(timestamp.replace(':', '_')).stem}.png"
        print(f"[+] 正在从视频抽取 {timestamp} 处的高清画面: {v_path.name}...")
        ok = extract_video_frame(v_path, timestamp, temp_frame)
        if not ok:
            raise RuntimeError(f"FFmpeg 抽取视频帧失败 (时间戳: {timestamp})")
        raw_bg_path = temp_frame
    else:
        raise ValueError("必须指定 --video 或 --bg-image 其中之一作为背景源！")

    # 2. 确定输出路径
    if output_path:
        out_file = pathlib.Path(output_path).resolve()
    elif video_path:
        v_path = pathlib.Path(video_path).resolve()
        out_file = v_path.parent / f"{v_path.stem}_封面.png"
    else:
        out_file = raw_bg_path.parent / "cover_1080p.png"

    out_file.parent.mkdir(parents=True, exist_ok=True)

    # 3. 确定白底科技牌母版
    b_path = pathlib.Path(banner_path) if banner_path else DEFAULT_BANNER_PATH
    if not b_path.exists():
        raise FileNotFoundError(f"未找到白底科技卡牌模版: {b_path}")

    # 4. 读取背景并构建 1920x1080 画布
    raw_bg = Image.open(raw_bg_path).convert("RGB")
    
    # 自动探测原片背景上沿主色调以做平滑填充 (取顶部前 10 行均值)
    top_crop = raw_bg.crop((0, 0, raw_bg.width, min(20, raw_bg.height)))
    import numpy as np
    top_rgb = tuple(int(c) for c in np.array(top_crop).mean(axis=(0, 1)))

    canvas = Image.new("RGB", (1920, 1080), color=top_rgb)

    # 缩放并下沉背景帧，为顶部标题牌留出舒适的呼吸间距
    scale_w = 1800
    scale_h = int(1080 * scale_w / 1920)
    bg_scaled = raw_bg.resize((scale_w, scale_h), Image.Resampling.LANCZOS)
    paste_x = (1920 - scale_w) // 2
    canvas.paste(bg_scaled, (paste_x, shift_y))

    # 5. 生成标题牌底部柔和微阴影
    shadow = Image.new("RGBA", (1920, 1080), (0, 0, 0, 0))
    s_draw = ImageDraw.Draw(shadow)
    s_draw.rectangle([0, 0, 1920, banner_h + 8], fill=(0, 0, 0, 180))
    shadow = shadow.filter(ImageFilter.GaussianBlur(10))

    canvas_rgba = canvas.convert("RGBA")
    canvas_rgba.paste(shadow, (0, 0), shadow)
    canvas = canvas_rgba.convert("RGB")

    # 6. 处理顶部白色卡牌与文字排版
    banner_img = Image.open(b_path).convert("RGB")
    banner_resized = banner_img.resize((1920, banner_h), Image.Resampling.LANCZOS)
    draw = ImageDraw.Draw(banner_resized)

    # 字体准备
    is_line1_en = all(ord(c) < 128 for c in line1.replace(" ", ""))
    f1 = get_best_font(is_english_only=is_line1_en, size=line1_size)
    f2 = get_best_font(is_english_only=False, size=line2_size)

    # 测量尺寸以完美居中
    bbox1 = draw.textbbox((0, 0), line1, font=f1)
    w1, h1 = bbox1[2] - bbox1[0], bbox1[3] - bbox1[1]

    bbox2 = draw.textbbox((0, 0), line2, font=f2)
    w2, h2 = bbox2[2] - bbox2[0], bbox2[3] - bbox2[1]

    spacing = 16
    total_text_h = h1 + h2 + spacing
    start_y = (banner_h - total_text_h) // 2 - 8

    x1 = (1920 - w1) // 2
    y1 = start_y
    draw.text((x1, y1), line1, fill=(0, 0, 0), font=f1)

    x2 = (1920 - w2) // 2
    y2 = y1 + h1 + spacing
    draw.text((x2, y2), line2, fill=(0, 0, 0), font=f2)

    # 7. 合并最终图层
    canvas.paste(banner_resized, (0, 0))
    canvas.save(out_file, quality=95)
    print(f"[✓] 高清封面生成成功: {out_file.resolve()} (1920x1080)")

    # 8. 清理临时抽帧
    if temp_frame and temp_frame.exists():
        try:
            temp_frame.unlink()
        except Exception:
            pass

    return out_file


def main():
    parser = argparse.ArgumentParser(
        description="视频高清发布封面生成器 (白底科技卡牌 + 原片抽帧 + 黑体居中排版)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
使用示例:
  1. 传入视频自动抽帧并生成封面 (中英双语):
     python generate_video_cover.py -v "path/to/video.mp4" --ts "00:00:18.5" --line1 "Your Prompts Kinda Suck" --line2 "为什么你写的提示词都不太行？"

  2. 自定义输出路径:
     python generate_video_cover.py -v "video.mp4" --line1 "标题一行" --line2 "标题二行" -o "custom_cover.png"

  3. 基于已有抽帧底图生成:
     python generate_video_cover.py --bg-image "frame.png" --line1 "标题" --line2 "副标题"
        """
    )
    parser.add_argument("--video", "-v", default=None, help="输入视频路径 (MP4/MKV等)")
    parser.add_argument("--bg-image", default=None, help="已有背景图片路径 (若指定则跳过视频抽帧)")
    parser.add_argument("--output", "-o", default=None, help="输出封面路径 (默认存入视频同目录)")
    parser.add_argument("--line1", "--title-en", default="Your Prompts Kinda Suck", help="主标题 (第一行，建议英文或大标)")
    parser.add_argument("--line2", "--title-zh", default="为什么你写的提示词都不太行？", help="副标题 (第二行，建议中文或解析)")
    parser.add_argument("--timestamp", "--ts", default="00:00:18.5", help="抽帧时间戳 (默认 00:00:18.5)")
    parser.add_argument("--shift-y", type=int, default=250, help="背景画面下沉像素数，留出呼吸间距 (默认 250)")
    parser.add_argument("--banner-h", type=int, default=280, help="顶部白底科技牌高度 (默认 280)")
    parser.add_argument("--banner-path", default=None, help="自定义白色科技卡牌母版路径")

    args = parser.parse_args()

    if not args.video and not args.bg_image:
        parser.error("必须提供 --video (-v) 或 --bg-image 之一作为背景图像源！")

    try:
        generate_cover(
            video_path=args.video,
            bg_image_path=args.bg_image,
            output_path=args.output,
            line1=args.line1,
            line2=args.line2,
            timestamp=args.timestamp,
            banner_path=args.banner_path,
            shift_y=args.shift_y,
            banner_h=args.banner_h
        )
    except Exception as e:
        print(f"[x] 生成封面失败: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
