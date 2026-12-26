#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
微信公众号 2.35:1 高清封面图两段式高精度合成工具 (Article Cover Generator)
归属于: 图文笔记全流程创制专家 (agent-image-text-note-creator)
设计风格: 爆款科技大字排版 + 5°动感前倾角 + 冰白/电光青双色渐变 + 8px防溢出深黑蓝描边 + 柔和3D高斯立体投影

用法示例:
  python generate_article_cover.py \
    --bg "path/to/bg.jpg" \
    --title "用 AI 干活的分水岭" \
    --subtitle "普通人在疯狂切窗口\n高手都在搭 “桥接”" \
    --highlight-title "分水岭" \
    --highlight-sub "“桥接”" \
    --layout single-safe \
    --output "path/to/cover_note.png" \
    --output-backup "path/to/cover.png" \
    --output-1x1 "path/to/cover_1x1_note.png" \
    --output-1x1-backup "path/to/cover_1x1.png"
"""

import os
import sys
import argparse
import pathlib
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import numpy as np

# Windows 控制台编码保护
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

WINDOWS_FONT_DIR = pathlib.Path(r"C:\Windows\Fonts")

def get_preferred_font(size: int) -> ImageFont.FreeTypeFont:
    """优先加载阿里巴巴普惠体 Bold，退化到思源黑体或微软雅黑粗体"""
    candidates = [
        WINDOWS_FONT_DIR / "Alibaba-PuHuiTi-Bold.otf",
        WINDOWS_FONT_DIR / "Noto Sans SC Bold (TrueType).otf",
        WINDOWS_FONT_DIR / "msyhbd.ttc",
        WINDOWS_FONT_DIR / "simhei.ttf",
    ]
    for p in candidates:
        if p.exists():
            return ImageFont.truetype(str(p), size)
    return ImageFont.load_default()

def render_text_strip(segments, font, stroke_width, stroke_fill, shear_angle_deg=5.0):
    """
    超采样渲染单行带渐变填充、描边与前倾角剪切的文本条
    使用 textlength 前进宽度保证汉字与西文字符间距自然，消除人为间隙
    segments: list of (text, (top_rgb, bot_rgb))
    """
    dummy = Image.new("RGBA", (10, 10))
    d = ImageDraw.Draw(dummy)
    
    advances = [d.textlength(t, font=font) for t, _ in segments]
    total_w = int(sum(advances))
    
    full_text = "".join(t for t, _ in segments)
    full_bbox = d.textbbox((0, 0), full_text, font=font, stroke_width=stroke_width)
    
    pad = stroke_width * 4 + 40
    canvas_w = total_w + pad * 2
    canvas_h = (full_bbox[3] - full_bbox[1]) + pad * 2
    
    strip = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))
    s_draw = ImageDraw.Draw(strip)
    
    y_draw = pad - full_bbox[1]
    
    # 1. 连续描边绘制
    cur_x = pad
    for (text, _), adv in zip(segments, advances):
        s_draw.text((cur_x, y_draw), text, font=font, fill=stroke_fill, stroke_width=stroke_width, stroke_fill=stroke_fill)
        cur_x += adv
        
    # 2. 局部应用渐变填充
    cur_x = pad
    for (text, (c_top, c_bot)), adv in zip(segments, advances):
        seg_mask = Image.new("L", (canvas_w, canvas_h), 0)
        sm_draw = ImageDraw.Draw(seg_mask)
        sm_draw.text((cur_x, y_draw), text, font=font, fill=255)
        
        seg_grad = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))
        for y in range(canvas_h):
            ratio = y / max(canvas_h, 1)
            r = int(c_top[0] * (1 - ratio) + c_bot[0] * ratio)
            g = int(c_top[1] * (1 - ratio) + c_bot[1] * ratio)
            b = int(c_top[2] * (1 - ratio) + c_bot[2] * ratio)
            for x_col in range(int(cur_x - stroke_width), int(cur_x + adv + stroke_width + 1)):
                if 0 <= x_col < canvas_w:
                    seg_grad.putpixel((x_col, y), (r, g, b, 255))
        strip.paste(seg_grad, (0, 0), seg_mask)
        cur_x += adv
        
    # 3. 仿斜体自然微倾
    shear = float(np.tan(np.radians(shear_angle_deg)))
    extra_w = int(canvas_h * abs(shear)) + 20
    expanded = Image.new("RGBA", (canvas_w + extra_w, canvas_h), (0, 0, 0, 0))
    expanded.paste(strip, (extra_w, 0))
    
    transformed = expanded.transform(
        expanded.size,
        Image.Transform.AFFINE,
        (1, shear, 0, 0, 1, 0),
        Image.Resampling.BICUBIC
    )
    
    bbox_t = transformed.getbbox()
    if bbox_t:
        transformed = transformed.crop(bbox_t)
        
    return transformed

def generate_cover(
    bg_path: str,
    title: str,
    subtitle: str,
    output_path: str,
    output_backup: str = None,
    output_1x1: str = None,
    output_1x1_backup: str = None,
    highlight_title: str = "",
    highlight_sub: str = "",
    layout: str = "single-safe",
    target_w: int = 1880,
    target_h: int = 800
):
    # 1. 2x 超采样底板裁剪与平滑放大
    w_2x, h_2x = target_w * 2, target_h * 2
    raw_bg = Image.open(bg_path)
    bw, bh = raw_bg.size
    
    crop_h = int(bw / (target_w / target_h))
    top = (bh - crop_h) // 2
    cropped = raw_bg.crop((0, top, bw, top + crop_h))
    base_2x = cropped.resize((w_2x, h_2x), Image.Resampling.LANCZOS).convert("RGBA")
    
    # 2. 呼吸渐变（确保文字与底图高对比，同时不遮挡右侧主体）
    gradient_2x = Image.new("RGBA", (w_2x, h_2x), (0, 0, 0, 0))
    g_draw = ImageDraw.Draw(gradient_2x)
    vignette_w = int(w_2x * 0.70) if "safe" in layout else int(w_2x * 0.64)
    for x in range(vignette_w):
        alpha = int(185 * (1 - (x / vignette_w) ** 1.8))
        g_draw.line([(x, 0), (x, h_2x)], fill=(8, 12, 20, alpha))
    base_2x = Image.alpha_composite(base_2x, gradient_2x)
    
    # 3. 字体与颜色令牌
    c_white_top = (255, 255, 255)
    c_white_bot = (220, 240, 255)
    c_cyan_top = (160, 245, 255)
    c_cyan_bot = (0, 210, 255)       # 电光青
    stroke_color = (6, 12, 26, 255)  # 深海黑蓝描边
    
    canvas = base_2x.copy()
    
    if layout in ["single-safe", "safe-single"]:
        # 方案一最新升级版：单行主标（76px）+ 双行大字副标（46px），严格收拢在 1:1 中央安全区内 (540~1340)
        start_x_2x = 1180  # 对应 1x: 590px (距 1:1 左边缘 540 留 50px)
        font_title_size_2x = 152  # 76px at 1x
        stroke_w_2x = 14          # 7px at 1x
        font_sub_size_2x = 92     # 46px at 1x (大字号，彻底清晰)
        
        font_title_2x = get_preferred_font(font_title_size_2x)
        font_sub_2x = get_preferred_font(font_sub_size_2x)
        
        # 构建单行标题分段
        if highlight_title and highlight_title in title:
            parts = title.split(highlight_title)
            segments = [
                (parts[0], (c_white_top, c_white_bot)),
                (highlight_title, (c_cyan_top, c_cyan_bot))
            ]
            if len(parts) > 1 and parts[1]:
                segments.append((parts[1], (c_white_top, c_white_bot)))
        else:
            segments = [(title, (c_white_top, c_white_bot))]
            
        line_img = render_text_strip(segments, font_title_2x, stroke_w_2x, stroke_color, shear_angle_deg=5.0)
        
        y_title_2x = 400  # 200px at 1x
        
        # 辉光与阴影
        pos = (start_x_2x, y_title_2x)
        glow_canvas = Image.new("RGBA", (w_2x, h_2x), (0, 0, 0, 0))
        glow_canvas.paste(Image.new("RGBA", line_img.size, (0, 140, 255, 110)), pos, line_img.split()[3])
        canvas = Image.alpha_composite(canvas, glow_canvas.filter(ImageFilter.GaussianBlur(32)))
        
        shadow_canvas = Image.new("RGBA", (w_2x, h_2x), (0, 0, 0, 0))
        shadow_canvas.paste(Image.new("RGBA", line_img.size, (4, 8, 18, 220)), (pos[0] + 16, pos[1] + 22), line_img.split()[3])
        canvas = Image.alpha_composite(canvas, shadow_canvas.filter(ImageFilter.GaussianBlur(10)))
        canvas.paste(line_img, pos, line_img)
        
        # 副标题双行解析
        raw_sub = subtitle.replace("\\n", "\n")
        if "\n" in raw_sub:
            sub_lines = [line.strip() for line in raw_sub.split("\n") if line.strip()]
        elif "，" in raw_sub:
            sub_lines = [line.strip() for line in raw_sub.split("，") if line.strip()]
        else:
            sub_lines = [raw_sub]
            
        sub_top_gap_2x = 80
        y_sub1_2x = y_title_2x + line_img.height + sub_top_gap_2x
        
        sub_overlay = Image.new("RGBA", (w_2x, h_2x), (0, 0, 0, 0))
        sd = ImageDraw.Draw(sub_overlay)
        
        if len(sub_lines) >= 2:
            sub_l1 = sub_lines[0]
            sub_l2 = sub_lines[1]
            y_sub2_2x = y_sub1_2x + int(font_sub_size_2x * 1.35)
            
            # 检查第二行的高亮词
            hl_target = ""
            if highlight_sub and highlight_sub in sub_l2:
                hl_target = highlight_sub
            elif highlight_sub.strip("“”\"'") and highlight_sub.strip("“”\"'") in sub_l2:
                # 尝试带引号匹配
                cand1 = f"“{highlight_sub.strip('“”\"')}”"
                if cand1 in sub_l2:
                    hl_target = cand1
                    
            if hl_target:
                p1, p2 = sub_l2.split(hl_target, 1)
                bb_p1 = sd.textbbox((0, 0), p1, font=font_sub_2x)
                w_p1 = bb_p1[2] - bb_p1[0]
                
                for dx, dy in [(2, 3), (4, 5), (6, 7)]:
                    sd.text((start_x_2x + dx, y_sub1_2x + dy), sub_l1, font=font_sub_2x, fill=(0, 0, 0, 240))
                    sd.text((start_x_2x + dx, y_sub2_2x + dy), p1, font=font_sub_2x, fill=(0, 0, 0, 240))
                    sd.text((start_x_2x + w_p1 + dx, y_sub2_2x + dy), hl_target, font=font_sub_2x, fill=(0, 0, 0, 240))
                    
                sd.text((start_x_2x, y_sub1_2x), sub_l1, font=font_sub_2x, fill=(235, 240, 248, 255))
                sd.text((start_x_2x, y_sub2_2x), p1, font=font_sub_2x, fill=(235, 240, 248, 255))
                sd.text((start_x_2x + w_p1, y_sub2_2x), hl_target, font=font_sub_2x, fill=(255, 122, 69, 255))
            else:
                for dx, dy in [(2, 3), (4, 5), (6, 7)]:
                    sd.text((start_x_2x + dx, y_sub1_2x + dy), sub_l1, font=font_sub_2x, fill=(0, 0, 0, 240))
                    sd.text((start_x_2x + dx, y_sub2_2x + dy), sub_l2, font=font_sub_2x, fill=(0, 0, 0, 240))
                sd.text((start_x_2x, y_sub1_2x), sub_l1, font=font_sub_2x, fill=(235, 240, 248, 255))
                sd.text((start_x_2x, y_sub2_2x), sub_l2, font=font_sub_2x, fill=(235, 240, 248, 255))
        else:
            # 单行副标
            single_sub = sub_lines[0]
            for dx, dy in [(2, 3), (4, 5), (6, 7)]:
                sd.text((start_x_2x + dx, y_sub1_2x + dy), single_sub, font=font_sub_2x, fill=(0, 0, 0, 240))
            sd.text((start_x_2x, y_sub1_2x), single_sub, font=font_sub_2x, fill=(235, 240, 248, 255))
            
        canvas = Image.alpha_composite(canvas, sub_overlay)
        
    elif layout in ["two-line-safe", "double_safe", "safe"]:
        # 双行主标 1:1 安全区自适应版式
        start_x_2x = 1160  # 对应 1x: 580px
        font_title_2x = get_preferred_font(210)  # 105px at 1x
        font_sub_2x = get_preferred_font(74)     # 37px at 1x
        stroke_w_2x = 18
        
        if highlight_title and highlight_title in title:
            p1 = title.split(highlight_title)[0]
            p2 = highlight_title
        else:
            mid = len(title) // 2
            p1, p2 = title[:mid], title[mid:]
            
        l1_img = render_text_strip([(p1, (c_white_top, c_white_bot))], font_title_2x, stroke_w_2x, stroke_color, shear_angle_deg=5.0)
        l2_img = render_text_strip([(p2, (c_cyan_top, c_cyan_bot))], font_title_2x, stroke_w_2x, stroke_color, 5.0)
        
        y_l1 = 260
        y_l2 = y_l1 + l1_img.height + 40
        y_sub_2x = y_l2 + l2_img.height + 70
        
        for pos, img_obj in [((start_x_2x, y_l1), l1_img), ((start_x_2x, y_l2), l2_img)]:
            g_canvas = Image.new("RGBA", (w_2x, h_2x), (0, 0, 0, 0))
            g_canvas.paste(Image.new("RGBA", img_obj.size, (0, 140, 255, 110)), pos, img_obj.split()[3])
            canvas = Image.alpha_composite(canvas, g_canvas.filter(ImageFilter.GaussianBlur(38)))
            
            s_canvas = Image.new("RGBA", (w_2x, h_2x), (0, 0, 0, 0))
            s_canvas.paste(Image.new("RGBA", img_obj.size, (4, 8, 18, 220)), (pos[0]+18, pos[1]+26), img_obj.split()[3])
            canvas = Image.alpha_composite(canvas, s_canvas.filter(ImageFilter.GaussianBlur(12)))
            
            canvas.paste(img_obj, pos, img_obj)
            
        # 传统单行副标题渲染
        sub_overlay = Image.new("RGBA", (w_2x, h_2x), (0, 0, 0, 0))
        s_draw = ImageDraw.Draw(sub_overlay)
        if highlight_sub and highlight_sub in subtitle:
            sub_p1, sub_p2 = subtitle.split(highlight_sub)[0], highlight_sub
        else:
            sub_p1, sub_p2 = subtitle, ""
        bbox_p1 = s_draw.textbbox((0, 0), sub_p1, font=font_sub_2x)
        w_p1 = bbox_p1[2] - bbox_p1[0]
        for dx, dy in [(2, 4), (4, 6), (6, 8)]:
            s_draw.text((start_x_2x + dx, y_sub_2x + dy), sub_p1, font=font_sub_2x, fill=(0, 0, 0, 230))
            if sub_p2:
                s_draw.text((start_x_2x + w_p1 + dx, y_sub_2x + dy), sub_p2, font=font_sub_2x, fill=(0, 0, 0, 230))
        s_draw.text((start_x_2x, y_sub_2x), sub_p1, font=font_sub_2x, fill=(226, 232, 240, 255))
        if sub_p2:
            s_draw.text((start_x_2x + w_p1, y_sub_2x), sub_p2, font=font_sub_2x, fill=(255, 122, 69, 255))
        canvas = Image.alpha_composite(canvas, sub_overlay)
        
    elif layout == "single":
        start_x_2x = int(target_w * 0.14)
        font_title_2x = get_preferred_font(220)
        font_sub_2x = get_preferred_font(84)
        stroke_w_2x = 16
        
        if highlight_title and highlight_title in title:
            parts = title.split(highlight_title)
            segments = [
                (parts[0], (c_white_top, c_white_bot)),
                (highlight_title, (c_cyan_top, c_cyan_bot))
            ]
            if len(parts) > 1 and parts[1]:
                segments.append((parts[1], (c_white_top, c_white_bot)))
        else:
            segments = [(title, (c_white_top, c_white_bot))]
            
        line_img = render_text_strip(segments, font_title_2x, stroke_w_2x, stroke_color, shear_angle_deg=5.0)
        y_title_2x = int(h_2x * 0.33)
        sub_spacing_2x = 90
        y_sub_2x = y_title_2x + line_img.height + sub_spacing_2x
        
        glow_canvas = Image.new("RGBA", (w_2x, h_2x), (0, 0, 0, 0))
        stamp = Image.new("RGBA", line_img.size, (0, 140, 255, 110))
        glow_canvas.paste(stamp, (start_x_2x, y_title_2x), line_img.split()[3])
        canvas = Image.alpha_composite(canvas, glow_canvas.filter(ImageFilter.GaussianBlur(38)))
        
        shadow_canvas = Image.new("RGBA", (w_2x, h_2x), (0, 0, 0, 0))
        s_stamp = Image.new("RGBA", line_img.size, (4, 8, 18, 220))
        shadow_canvas.paste(s_stamp, (start_x_2x + 16, y_title_2x + 24), line_img.split()[3])
        canvas = Image.alpha_composite(canvas, shadow_canvas.filter(ImageFilter.GaussianBlur(12)))
        canvas.paste(line_img, (start_x_2x, y_title_2x), line_img)
        
        sub_overlay = Image.new("RGBA", (w_2x, h_2x), (0, 0, 0, 0))
        s_draw = ImageDraw.Draw(sub_overlay)
        if highlight_sub and highlight_sub in subtitle:
            sub_p1, sub_p2 = subtitle.split(highlight_sub)[0], highlight_sub
        else:
            sub_p1, sub_p2 = subtitle, ""
        bbox_p1 = s_draw.textbbox((0, 0), sub_p1, font=font_sub_2x)
        w_p1 = bbox_p1[2] - bbox_p1[0]
        for dx, dy in [(2, 4), (4, 6), (6, 8)]:
            s_draw.text((start_x_2x + dx, y_sub_2x + dy), sub_p1, font=font_sub_2x, fill=(0, 0, 0, 230))
            if sub_p2:
                s_draw.text((start_x_2x + w_p1 + dx, y_sub_2x + dy), sub_p2, font=font_sub_2x, fill=(0, 0, 0, 230))
        s_draw.text((start_x_2x, y_sub_2x), sub_p1, font=font_sub_2x, fill=(226, 232, 240, 255))
        if sub_p2:
            s_draw.text((start_x_2x + w_p1, y_sub_2x), sub_p2, font=font_sub_2x, fill=(255, 122, 69, 255))
        canvas = Image.alpha_composite(canvas, sub_overlay)
        
    else:
        # 传统双行布局
        font_title_2x = get_preferred_font(252)
        font_sub_2x = get_preferred_font(88)
        stroke_w_2x = 16
        start_x_2x = int(target_w * 0.14)
        
        if highlight_title and highlight_title in title:
            p1 = title.split(highlight_title)[0]
            p2 = highlight_title
        else:
            mid = len(title) // 2
            p1, p2 = title[:mid], title[mid:]
            
        l1_img = render_text_strip([(p1, (c_white_top, c_white_bot))], font_title_2x, stroke_w_2x, stroke_color, shear_angle_deg=5.5)
        l2_img = render_text_strip([(p2, (c_cyan_top, c_cyan_bot))], font_title_2x, stroke_w_2x, stroke_color, shear_angle_deg=5.5)
        
        y_title_2x = int(h_2x * 0.17)
        line_gap_2x = 60
        sub_spacing_2x = 100
        
        y_l1 = y_title_2x
        y_l2 = y_l1 + l1_img.height + line_gap_2x
        y_sub_2x = y_l2 + l2_img.height + sub_spacing_2x
        
        for pos, img_obj in [( (start_x_2x, y_l1), l1_img), ((start_x_2x, y_l2), l2_img)]:
            g_canvas = Image.new("RGBA", (w_2x, h_2x), (0, 0, 0, 0))
            g_canvas.paste(Image.new("RGBA", img_obj.size, (0, 140, 255, 100)), pos, img_obj.split()[3])
            canvas = Image.alpha_composite(canvas, g_canvas.filter(ImageFilter.GaussianBlur(38)))
            
            s_canvas = Image.new("RGBA", (w_2x, h_2x), (0, 0, 0, 0))
            s_canvas.paste(Image.new("RGBA", img_obj.size, (4, 8, 18, 220)), (pos[0]+18, pos[1]+26), img_obj.split()[3])
            canvas = Image.alpha_composite(canvas, s_canvas.filter(ImageFilter.GaussianBlur(12)))
            
            canvas.paste(img_obj, pos, img_obj)
            
        sub_overlay = Image.new("RGBA", (w_2x, h_2x), (0, 0, 0, 0))
        s_draw = ImageDraw.Draw(sub_overlay)
        if highlight_sub and highlight_sub in subtitle:
            sub_p1, sub_p2 = subtitle.split(highlight_sub)[0], highlight_sub
        else:
            sub_p1, sub_p2 = subtitle, ""
        bbox_p1 = s_draw.textbbox((0, 0), sub_p1, font=font_sub_2x)
        w_p1 = bbox_p1[2] - bbox_p1[0]
        for dx, dy in [(2, 4), (4, 6), (6, 8)]:
            s_draw.text((start_x_2x + dx, y_sub_2x + dy), sub_p1, font=font_sub_2x, fill=(0, 0, 0, 230))
            if sub_p2:
                s_draw.text((start_x_2x + w_p1 + dx, y_sub_2x + dy), sub_p2, font=font_sub_2x, fill=(0, 0, 0, 230))
        s_draw.text((start_x_2x, y_sub_2x), sub_p1, font=font_sub_2x, fill=(226, 232, 240, 255))
        if sub_p2:
            s_draw.text((start_x_2x + w_p1, y_sub_2x), sub_p2, font=font_sub_2x, fill=(255, 122, 69, 255))
        canvas = Image.alpha_composite(canvas, sub_overlay)
        
    # 5. Lanczos 平滑降采样至目标 1x 分辨率 (2.35:1)
    final_1x = canvas.resize((target_w, target_h), Image.Resampling.LANCZOS).convert("RGB")
    
    pathlib.Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    final_1x.save(output_path, quality=95)
    print(f"[OK] Generated 2.35:1 Cover: {output_path} ({target_w}x{target_h})")
    
    if output_backup:
        pathlib.Path(output_backup).parent.mkdir(parents=True, exist_ok=True)
        final_1x.save(output_backup, quality=95)
        print(f"[OK] Backup 2.35:1 Cover: {output_backup}")

    # 6. 生成 1:1 正方形裁切图 (540~1340, 800x800)
    crop_x1 = int((target_w - target_h) / 2) # (1880 - 800) / 2 = 540
    crop_x2 = crop_x1 + target_h            # 540 + 800 = 1340
    crop_1x1 = final_1x.crop((crop_x1, 0, crop_x2, target_h))
    
    if output_1x1:
        pathlib.Path(output_1x1).parent.mkdir(parents=True, exist_ok=True)
        crop_1x1.save(output_1x1, quality=95)
        print(f"[OK] Generated 1:1 Cover: {output_1x1} ({target_h}x{target_h})")
        
    if output_1x1_backup:
        pathlib.Path(output_1x1_backup).parent.mkdir(parents=True, exist_ok=True)
        crop_1x1.save(output_1x1_backup, quality=95)
        print(f"[OK] Backup 1:1 Cover: {output_1x1_backup}")

def main():
    parser = argparse.ArgumentParser(description="微信公众号 2.35:1 高清封面图两段式合成器")
    parser.add_argument("--bg", required=True, help="纯净背景图路径 (无字)")
    parser.add_argument("--title", required=True, help="主标题文本")
    parser.add_argument("--subtitle", required=True, help="副标题文本")
    parser.add_argument("--highlight-title", default="", help="主标题中需要高亮成电光青的关键词")
    parser.add_argument("--highlight-sub", default="", help="副标题中需要高亮成信号橙的关键词")
    parser.add_argument("--layout", choices=["single-safe", "safe-single", "two-line-safe", "double_safe", "safe", "single", "two-line"], default="single-safe", help="排版模式: single-safe 单行安全区(推荐) / two-line-safe 双行安全区 / single 单行 / two-line 双行")
    parser.add_argument("--output", required=True, help="2.35:1 主输出路径 (如 cover_xxx.png)")
    parser.add_argument("--output-backup", default="", help="2.35:1 备份路径 (如 cover.png)")
    parser.add_argument("--output-1x1", default="", help="1:1 正方形输出路径 (如 cover_1x1_xxx.png)")
    parser.add_argument("--output-1x1-backup", default="", help="1:1 正方形备份路径 (如 cover_1x1.png)")
    
    args = parser.parse_args()
    generate_cover(
        bg_path=args.bg,
        title=args.title,
        subtitle=args.subtitle,
        output_path=args.output,
        output_backup=args.output_backup,
        output_1x1=args.output_1x1,
        output_1x1_backup=args.output_1x1_backup,
        highlight_title=args.highlight_title,
        highlight_sub=args.highlight_sub,
        layout=args.layout
    )

if __name__ == "__main__":
    main()
