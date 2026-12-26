#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
微信公众号全真多端本地模拟预览生成器 (WeChat Article Local Preview Simulator)
归属于: 图文笔记全流程创制专家 (agent-image-text-note-creator)
功能:
  在无需上传公众号后台的情况下，本地一键生成 100% 仿真微信公众号正式发文后的多端读者视角：
  1. 📱 订阅号信息流大卡片 (2.35:1 封面展示效果与标题截断)
  2. 💬 微信聊天/朋友圈分享卡片 (1:1 正方形中央安全区裁切核查)
  3. 📲 移动端真机正文阅读页 (iPhone 微信视口、去除重复标题、去除草稿工作区元数据、SVG 自适应、点赞底栏)
  4. 💻 PC 桌面端公众号文章 (677px 居中大屏版式)
  5. 📐 1:1 安全区可视标尺 (一秒排查封面标题与主体是否被方形截断)

用法示例:
  python preview_wechat_article.py "E:/BaiduSyncdisk/WorkSpace/社交媒体/草稿箱/多智能体单向桥接架构"
"""

import os
import re
import sys
import json
import base64
import argparse
import pathlib
from PIL import Image
import markdown
from bs4 import BeautifulSoup

# Windows 控制台编码保护
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass


def image_to_base64_data_uri(img_path: pathlib.Path) -> str:
    """将本地图片转换为 base64 data URI，实现预览页零依赖随处可看"""
    if not img_path.exists():
        return ""
    suffix = img_path.suffix.lower().replace(".", "")
    mime = "image/png" if suffix == "png" else ("image/jpeg" if suffix in ["jpg", "jpeg"] else "image/svg+xml")
    data = base64.b64encode(img_path.read_bytes()).decode("utf-8")
    return f"data:{mime};base64,{data}"


def crop_center_square_base64(img_path: pathlib.Path) -> str:
    """从 2.35:1 封面图中裁切正中央 1:1 正方形并转为 base64"""
    if not img_path.exists():
        return ""
    try:
        with Image.open(img_path) as im:
            w, h = im.size
            side = min(w, h)
            left = (w - side) // 2
            top = (h - side) // 2
            cropped = im.crop((left, top, left + side, top + side))
            
            # 缩放到 300x300 高清缩略图
            thumb = cropped.resize((300, 300), Image.Resampling.LANCZOS)
            import io
            buf = io.BytesIO()
            thumb.save(buf, format="PNG")
            b64 = base64.b64encode(buf.getvalue()).decode("utf-8")
            return f"data:image/png;base64,{b64}"
    except Exception as e:
        print(f"[Warn] Failed to crop center square: {e}")
        return image_to_base64_data_uri(img_path)


def extract_metadata_and_clean_body(md_text: str) -> tuple[dict, str]:
    """
    清洗 Markdown 并提取元数据，严格对齐微信公众号正式发布标准：
    1. 提取 H1 标题
    2. 提取草稿头部元数据字段（作者、类型、状态、来源素材、核心受众、一句话价值、阅读时长）
    3. 彻底清除发布时严禁出现的元素：
       - 顶部封面图引用 ![[cover...]]
       - 重复的 H1 大标题 (# ...) -> 微信顶部标题栏已原生呈现
       - 内部草稿元数据块 (> **作者** ... 到紧随其后的 --- 分割线) -> 包含本地路径与草稿版本，正式发文必须剔除
    """
    lines = md_text.splitlines()
    meta = {
        "title": "",
        "author": "CC",
        "type": "图文笔记",
        "status": "",
        "source": "",
        "audience": "",
        "value": "",
        "read_time": "约 8 分钟",
        "raw_meta_lines": []
    }
    
    # 提取标题
    for line in lines:
        s = line.strip()
        if s.startswith("# "):
            meta["title"] = s[2:].strip()
            break
            
    # 提取元数据行并确定范围
    in_meta_block = False
    meta_start_idx = -1
    meta_end_idx = -1
    
    for idx, raw_line in enumerate(lines):
        line = raw_line.strip()
        if line.startswith("> **作者**") or line.startswith("> **【作者】**") or line.startswith("> **类型**") or line.startswith("> **状态**"):
            if not in_meta_block:
                in_meta_block = True
                meta_start_idx = idx
                
        if in_meta_block:
            meta["raw_meta_lines"].append(raw_line)
            if "一句话价值" in line:
                m = re.search(r'一句话价值[：:]\s*(.+)', line)
                if m: meta["value"] = m.group(1).strip()
            elif "阅读时长" in line:
                m = re.search(r'阅读时长[：:]\s*(.+)', line)
                if m: meta["read_time"] = m.group(1).strip()
            elif "作者" in line:
                m = re.search(r'作者[：:]\s*(.+)', line)
                if m: meta["author"] = m.group(1).strip()
            elif "来源素材" in line:
                m = re.search(r'来源素材[：:]\s*(.+)', line)
                if m: meta["source"] = m.group(1).strip()
            elif "状态" in line:
                m = re.search(r'状态[：:]\s*(.+)', line)
                if m: meta["status"] = m.group(1).strip()
            elif "核心受众" in line:
                m = re.search(r'核心受众[：:]\s*(.+)', line)
                if m: meta["audience"] = m.group(1).strip()
                
            # 检查元数据块结束
            next_idx = idx + 1
            if next_idx < len(lines):
                next_line = lines[next_idx].strip()
                if not next_line.startswith(">"):
                    # 越过空行寻找紧随其后的 --- 分割线
                    scan_idx = next_idx
                    while scan_idx < len(lines) and not lines[scan_idx].strip():
                        scan_idx += 1
                    if scan_idx < len(lines) and lines[scan_idx].strip() in ["---", "***", "___"]:
                        scan_idx += 1
                        while scan_idx < len(lines) and not lines[scan_idx].strip():
                            scan_idx += 1
                        meta_end_idx = scan_idx
                    else:
                        meta_end_idx = next_idx
                    in_meta_block = False
                    break
                    
    # 构建纯净正文
    clean_lines = []
    i = 0
    h1_stripped = False
    
    while i < len(lines):
        s = lines[i].strip()
        # 跳过开头的封面引用
        if not clean_lines and re.match(r'!\[\[cover.*?\]\]', s, re.IGNORECASE):
            i += 1
            continue
        # 跳过首个 H1 标题
        if not h1_stripped and s.startswith("# ") and s[2:].strip() == meta["title"]:
            h1_stripped = True
            i += 1
            continue
        # 跳过草稿元数据块及其紧随的 --- 分割线
        if meta_start_idx != -1 and meta_start_idx <= i < meta_end_idx:
            i += 1
            continue
            
        clean_lines.append(lines[i])
        i += 1
        
    clean_body_md = "\n".join(clean_lines).strip()
    return meta, clean_body_md


def parse_markdown_to_wechat_html(clean_md: str, attachments_dir: pathlib.Path) -> str:
    """解析已经过滤后的纯净 Markdown 并转为高保真微信排版 HTML"""
    # 将 ![[xxx.svg]] 或 ![[xxx.png]] 替换为临时特殊标记
    wiki_img_pattern = re.compile(r'!\[\[(.*?)\]\]')
    
    def repl_wiki(match):
        raw_name = match.group(1).strip()
        clean_name = raw_name.replace("attachments/", "").replace("attachments\\", "").replace("./attachments/", "")
        img_path = attachments_dir / clean_name
        if not img_path.exists() and (attachments_dir / raw_name).exists():
            img_path = attachments_dir / raw_name
        if img_path.suffix.lower() == ".svg" and img_path.exists():
            svg_content = img_path.read_text(encoding="utf-8")
            # 清理 xml 声明，直接作为内联 SVG 嵌入
            svg_content = re.sub(r'<\?xml.*?\?>', '', svg_content)
            return f'\n\n<div class="wechat-svg-container my-6 w-full flex justify-center overflow-hidden rounded-xl border border-slate-200 shadow-sm bg-white p-2">{svg_content}</div>\n\n'
        elif img_path.exists():
            data_uri = image_to_base64_data_uri(img_path)
            return f'\n\n<div class="my-6 w-full flex justify-center"><img src="{data_uri}" class="rounded-xl border border-slate-200 shadow-sm max-w-full h-auto" /></div>\n\n'
        else:
            return f'<p class="text-rose-500 text-xs italic">[Missing image: {filename}]</p>'

    processed_md = wiki_img_pattern.sub(repl_wiki, clean_md)
    
    # 渲染 Markdown
    raw_html = markdown.markdown(
        processed_md,
        extensions=['tables', 'fenced_code', 'nl2br']
    )
    
    soup = BeautifulSoup(raw_html, "html.parser")
    
    # 给各级元素注入微信原生视觉样式类
    for h2 in soup.find_all("h2"):
        h2['class'] = "text-lg font-bold text-slate-900 mt-8 mb-4 pl-3 border-l-4 border-blue-600 flex items-center"
        
    for h3 in soup.find_all("h3"):
        h3['class'] = "text-base font-bold text-slate-800 mt-6 mb-3"
        
    for p in soup.find_all("p"):
        if not p.get('class'):
            p['class'] = "text-[15.5px] text-[#2c3e50] leading-[1.8] my-4 text-justify font-normal tracking-wide"
            
    for bq in soup.find_all("blockquote"):
        bq['class'] = "bg-[#f8fafc] border-l-4 border-blue-500 rounded-r-lg px-4 py-3 my-5 text-[14.5px] text-slate-600 space-y-1 shadow-sm"
        
    for ul in soup.find_all("ul"):
        ul['class'] = "list-disc pl-5 my-4 space-y-2 text-[15px] text-slate-700 leading-relaxed"
        
    for ol in soup.find_all("ol"):
        ol['class'] = "list-decimal pl-5 my-4 space-y-2 text-[15px] text-slate-700 leading-relaxed"
        
    for code in soup.find_all("code"):
        if code.parent.name != "pre":
            code['class'] = "bg-slate-100 text-pink-600 px-1.5 py-0.5 rounded text-[13.5px] font-mono mx-0.5"
            
    for pre in soup.find_all("pre"):
        pre['class'] = "bg-slate-900 text-slate-100 p-4 rounded-xl my-5 text-[13px] font-mono overflow-x-auto leading-relaxed"
        
    for hr in soup.find_all("hr"):
        hr['class'] = "border-t border-slate-200 my-8"
        
    for table in soup.find_all("table"):
        table['class'] = "w-full text-left border-collapse text-[13.5px] my-5"
        for th in table.find_all("th"):
            th['class'] = "border-b-2 border-slate-300 bg-slate-100 px-3 py-2.5 font-bold text-slate-800"
        for td in table.find_all("td"):
            td['class'] = "border-b border-slate-200 px-3 py-2.5 text-slate-700"

    return str(soup)


def build_full_simulator_html(
    meta: dict,
    cover_base64: str,
    center_square_base64: str,
    body_html: str,
    raw_md_path: str,
    json_metadata: dict = None,
    dedicated_1x1_base64: str = ""
) -> str:
    """构建单文件内聚的 4-in-1 微信公众号本地模拟器（100% 真实发布读者视点）"""
    title = meta["title"]
    clean_summary = meta.get("value") or (json_metadata.get("source_value", "") if json_metadata else "") or "用“单向桥接”打破多智能体混乱群聊困局，把管理复杂度从 O(N) 降维到“老板-秘书-员工”模型的 O(1)。"
    author_name = meta.get("author", "CC")
    if "（" in author_name:
        author_name = author_name.split("（")[0].strip()
    read_time = meta.get("read_time", "约 8 分钟")

    # 默认优先使用的 1:1 图片（如果有专属定制 1:1，则默认采用专属定制图）
    primary_1x1 = dedicated_1x1_base64 if dedicated_1x1_base64 else center_square_base64

    # 构建隐藏的草稿元数据调试卡片
    draft_meta_html = ""
    if meta.get("status") or meta.get("source"):
        draft_meta_html = f"""
        <div id="draftMetaBox" class="hidden my-4 p-3.5 bg-amber-50 border border-amber-200 rounded-xl text-xs text-amber-900 space-y-1.5 shadow-sm">
          <div class="font-bold flex items-center justify-between text-amber-800 border-b border-amber-200/60 pb-1">
            <span class="flex items-center gap-1.5">🔒 <span>内部草稿元数据工作区（微信发布时自动剔除）</span></span>
            <span class="text-[10px] bg-amber-200 text-amber-900 px-1.5 py-0.2 rounded font-mono">内部调试可见</span>
          </div>
          <div class="text-[11.5px] text-amber-800/90 space-y-0.5">
            <div><strong>当前状态：</strong> {meta.get('status', '无')}</div>
            <div class="truncate"><strong>来源素材：</strong> <code class="text-[10.5px] bg-amber-100 px-1 py-0.5 rounded font-mono">{meta.get('source', '无')}</code></div>
            <div><strong>核心受众：</strong> {meta.get('audience', '无')}</div>
            <div><strong>一句话价值：</strong> {meta.get('value', '无')}</div>
            <div><strong>阅读时长：</strong> {meta.get('read_time', '无')}</div>
          </div>
        </div>
        """
    
    html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>微信公众号多端实战预览器 · {title}</title>
  <!-- Tailwind CSS -->
  <script src="https://www.gstatic.com/antigravity/web/dev/tailwindcss.min.js"></script>
  <style>
    /* 微信标准阅读字体阶梯与平滑渲染 */
    body {{
      font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", "WenQuanYi Micro Hei", sans-serif;
      -webkit-font-smoothing: antialiased;
      background-color: #0b0f19;
    }}
    /* 模拟手机外壳滚动条 */
    .mobile-scroll::-webkit-scrollbar {{
      width: 4px;
    }}
    .mobile-scroll::-webkit-scrollbar-thumb {{
      background: #cbd5e1;
      border-radius: 4px;
    }}
    /* SVG 矢量图响应式容器 */
    .wechat-svg-container svg {{
      max-width: 100% !important;
      height: auto !important;
      display: block;
      margin: 0 auto;
    }}
    /* 1:1 安全区高亮动画网格 */
    .safe-area-overlay {{
      background: radial-gradient(circle, rgba(0,210,255,0.08) 0%, rgba(0,0,0,0.65) 100%);
    }}
  </style>
</head>
<body class="text-slate-100 min-h-screen flex flex-col">

  <!-- 顶部主控导航栏 -->
  <header class="bg-slate-900/90 backdrop-blur-md border-b border-slate-800 sticky top-0 z-50 px-6 py-3.5 flex flex-wrap items-center justify-between gap-4">
    <div class="flex items-center gap-3">
      <div class="w-8 h-8 rounded-lg bg-gradient-to-tr from-emerald-500 to-teal-400 flex items-center justify-center text-white font-bold shadow-md shadow-emerald-500/20">
        微
      </div>
      <div>
        <div class="flex items-center gap-2">
          <h1 class="text-sm font-semibold text-white tracking-wide">微信公众号真机排版模拟器</h1>
          <span class="text-[10px] px-2 py-0.5 rounded-full bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 font-mono">100% 真实发布读者视点</span>
        </div>
        <p class="text-xs text-slate-400 truncate max-w-md mt-0.5">{title}</p>
      </div>
    </div>

    <!-- 视图切换 Tabs -->
    <div class="flex items-center bg-slate-950/80 p-1 rounded-xl border border-slate-800 text-xs font-medium">
      <button onclick="switchTab('feed')" id="tab-feed" class="tab-btn px-3.5 py-1.5 rounded-lg transition-all flex items-center gap-1.5 text-slate-300 hover:text-white">
        <span>📱</span> 订阅号大卡片
      </button>
      <button onclick="switchTab('share')" id="tab-share" class="tab-btn px-3.5 py-1.5 rounded-lg transition-all flex items-center gap-1.5 text-slate-300 hover:text-white">
        <span>💬</span> 1:1 分享裁切核查
      </button>
      <button onclick="switchTab('reader')" id="tab-reader" class="tab-btn px-3.5 py-1.5 rounded-lg transition-all flex items-center gap-1.5 bg-blue-600 text-white shadow-sm">
        <span>📲</span> 移动端沉浸阅读
      </button>
      <button onclick="switchTab('desktop')" id="tab-desktop" class="tab-btn px-3.5 py-1.5 rounded-lg transition-all flex items-center gap-1.5 text-slate-300 hover:text-white">
        <span>💻</span> PC 桌面端大屏
      </button>
    </div>

    <!-- 辅助开关 -->
    <div class="flex items-center gap-3 text-xs">
      <label class="flex items-center gap-2 cursor-pointer text-slate-300 hover:text-white transition-colors bg-slate-800/60 px-3 py-1.5 rounded-lg border border-slate-700/60">
        <input type="checkbox" id="safeAreaToggle" onchange="toggleSafeArea(this.checked)" class="accent-blue-500 rounded cursor-pointer">
        <span>📐 1:1 安全框标尺</span>
      </label>
      <label class="flex items-center gap-2 cursor-pointer text-slate-300 hover:text-white transition-colors bg-slate-800/60 px-3 py-1.5 rounded-lg border border-slate-700/60">
        <input type="checkbox" id="draftMetaToggle" onchange="toggleDraftMeta(this.checked)" class="accent-amber-500 rounded cursor-pointer">
        <span>🔒 草稿元数据调试</span>
      </label>
    </div>
  </header>

  <!-- 主体工作区 -->
  <main class="flex-1 p-4 sm:p-8 flex justify-center items-start overflow-y-auto">

    <!-- ==================== 视图 1: 订阅号信息流大卡片 ==================== -->
    <section id="view-feed" class="view-panel hidden w-full max-w-md mx-auto space-y-6">
      <div class="bg-slate-900 border border-slate-800 rounded-2xl p-4 shadow-xl">
        <div class="text-xs text-slate-400 mb-3 flex items-center justify-between">
          <span class="font-medium text-slate-300">微信“订阅号消息”主页呈现</span>
          <span class="text-[11px] text-slate-500">2.35:1 头条卡片</span>
        </div>

        <!-- 仿真微信卡片 -->
        <div class="bg-white rounded-xl overflow-hidden shadow-lg border border-slate-100 text-slate-800 transition-transform duration-200 hover:shadow-2xl">
          <!-- 账号信息 -->
          <div class="px-4 py-3 flex items-center justify-between border-b border-slate-100/80">
            <div class="flex items-center gap-2.5">
              <div class="w-7 h-7 rounded-full bg-gradient-to-tr from-blue-600 to-indigo-500 flex items-center justify-center text-white text-[11px] font-bold">
                CC
              </div>
              <div>
                <div class="text-[13px] font-semibold text-slate-900 leading-none">CC的思考笔记</div>
                <div class="text-[10px] text-slate-400 mt-0.5">昨天 20:30</div>
              </div>
            </div>
            <div class="text-slate-400 text-sm">···</div>
          </div>

          <!-- 2.35:1 封面大图 -->
          <div class="relative w-full aspect-[2.35/1] bg-slate-900 overflow-hidden group">
            <img src="{cover_base64}" alt="Cover" class="w-full h-full object-cover">
            
            <!-- 1:1 安全区半透明标尺 -->
            <div class="safe-area-box hidden absolute inset-y-0 left-1/2 -translate-x-1/2 h-full aspect-square border-2 border-dashed border-cyan-400 bg-cyan-400/10 pointer-events-none flex items-center justify-center">
              <span class="bg-cyan-900/80 text-cyan-300 text-[10px] px-1.5 py-0.5 rounded font-mono">1:1 中央安全区 (800×800)</span>
            </div>
          </div>

          <!-- 标题与摘要 -->
          <div class="p-4 space-y-2">
            <h2 class="text-base font-bold text-slate-900 leading-snug line-clamp-2">
              {title}
            </h2>
            <p class="text-xs text-slate-500 leading-relaxed line-clamp-2">
              {clean_summary}
            </p>
          </div>

          <!-- 底部互动 -->
          <div class="px-4 py-2.5 bg-slate-50/70 border-t border-slate-100 flex items-center justify-between text-[11px] text-slate-400">
            <span>阅读全文</span>
            <div class="flex items-center gap-3">
              <span>赞 82</span>
              <span>在看 46</span>
            </div>
          </div>
        </div>
      </div>

      <!-- 诊断提示 -->
      <div class="bg-blue-950/40 border border-blue-800/40 rounded-xl p-4 text-xs text-slate-300 space-y-2">
        <div class="font-bold text-blue-400 flex items-center gap-1.5">
          <span>💡</span> 封面信息流扫读核查标准：
        </div>
        <p>1. 标题是否能在移动端 1 秒抓取痛点与权威解药；</p>
        <p>2. 封面图中的大字排版（“{title}”）与卡片下方标题形成视觉呼应；</p>
        <p>3. 右侧 3D 连接插头在 2.35:1 视野内比例丰满（高度 ≥ 80%），左侧留白充盈。</p>
      </div>
    </section>

    <!-- ==================== 视图 2: 微信聊天 / 朋友圈分享裁切核查 ==================== -->
    <section id="view-share" class="view-panel hidden w-full max-w-xl mx-auto space-y-6">
      
      <!-- 1:1 模式切换器 -->
      <div class="bg-slate-900 border border-slate-800 rounded-2xl p-4 shadow-xl flex items-center justify-between">
        <div>
          <div class="text-xs font-semibold text-slate-200">1:1 正方形缩略图源选择</div>
          <div class="text-[11px] text-slate-400 mt-0.5">对比“专属独立定制 1:1”与“微信系统居中强切”</div>
        </div>
        <div class="flex items-center bg-slate-950 p-1 rounded-xl border border-slate-800 text-xs">
          <button id="btn-thumb-dedicated" onclick="switchThumbnailMode('dedicated')" class="px-3 py-1 rounded-lg bg-blue-600 text-white font-medium shadow-sm transition-all">
            ✨ 专属 1:1 定制 (推荐)
          </button>
          <button id="btn-thumb-center" onclick="switchThumbnailMode('center')" class="px-3 py-1 rounded-lg text-slate-400 hover:text-slate-200 transition-all">
            ✂️ 微信 2.35:1 居中强切
          </button>
        </div>
      </div>

      <!-- 微信私聊/群聊卡片 -->
      <div class="bg-slate-900 border border-slate-800 rounded-2xl p-5 shadow-xl space-y-4">
        <div class="text-xs text-slate-400 flex items-center justify-between">
          <span class="font-medium text-slate-200">1. 微信好友/群聊分享卡片</span>
          <span id="thumb-mode-tag" class="text-[11px] text-cyan-400 font-mono">专属定制 800×800</span>
        </div>

        <!-- 聊天气泡仿真 -->
        <div class="flex items-start gap-3 bg-[#ededed] p-5 rounded-2xl">
          <div class="w-10 h-10 rounded-lg bg-blue-600 flex-shrink-0 flex items-center justify-center text-white font-bold text-sm shadow">
            CC
          </div>

          <!-- 微信链接卡片 -->
          <div class="bg-white rounded-lg p-3 max-w-xs shadow-sm border border-slate-200/80 cursor-pointer">
            <div class="flex items-start gap-3">
              <div class="flex-1 space-y-1">
                <div class="text-[13.5px] font-semibold text-slate-900 leading-snug line-clamp-2">
                  {title}
                </div>
                <div class="text-[11px] text-slate-500 line-clamp-2 leading-relaxed">
                  {clean_summary}
                </div>
              </div>
              <!-- 1:1 正方形缩略图 -->
              <div class="w-14 h-14 rounded-md overflow-hidden bg-slate-900 flex-shrink-0 border border-slate-100">
                <img id="thumb-chat-img" src="{primary_1x1}" alt="1:1 Thumbnail" class="w-full h-full object-cover">
              </div>
            </div>
            <div class="mt-2.5 pt-1.5 border-t border-slate-100 text-[10px] text-slate-400 flex items-center gap-1">
              <span class="text-[9px] text-emerald-600">●</span> 微信图文
            </div>
          </div>
        </div>
      </div>

      <!-- 朋友圈分享卡片 -->
      <div class="bg-slate-900 border border-slate-800 rounded-2xl p-5 shadow-xl space-y-3">
        <div class="text-xs text-slate-400 flex items-center justify-between">
          <span class="font-medium text-slate-200">2. 微信朋友圈动态分享卡片</span>
        </div>
        <div class="bg-white rounded-xl p-4 border border-slate-100 text-slate-800">
          <div class="flex items-center gap-3 bg-slate-50 p-2.5 rounded-lg border border-slate-100">
            <div class="w-12 h-12 rounded overflow-hidden bg-slate-900 flex-shrink-0">
              <img id="thumb-moments-img" src="{primary_1x1}" alt="Moments Thumb" class="w-full h-full object-cover">
            </div>
            <div class="text-[13px] font-semibold text-slate-900 line-clamp-2 leading-snug">
              {title}
            </div>
          </div>
        </div>
      </div>

      <!-- 全局标尺对比 -->
      <div class="bg-slate-900 border border-slate-800 rounded-2xl p-5 shadow-xl space-y-3">
        <div class="text-xs text-slate-400 flex items-center justify-between">
          <span class="font-medium text-slate-200">3. 封面图原图 1:1 裁切范围全景标尺 (1880 × 800)</span>
          <span class="text-[11px] text-cyan-400">中央 X=540 ~ 1340 区域</span>
        </div>
        <div class="relative w-full aspect-[2.35/1] rounded-xl overflow-hidden border border-slate-700 bg-slate-950">
          <img src="{cover_base64}" alt="Full Cover" class="w-full h-full object-cover">
          <!-- 核心安全区遮罩 -->
          <div class="absolute inset-y-0 left-0 w-[28.7%] bg-black/60 backdrop-blur-[2px] flex items-center justify-center text-[10px] text-slate-400 font-mono border-r border-cyan-400/40">
            左侧裁切区 (540px)
          </div>
          <div class="absolute inset-y-0 right-0 w-[28.7%] bg-black/60 backdrop-blur-[2px] flex items-center justify-center text-[10px] text-slate-400 font-mono border-l border-cyan-400/40">
            右侧裁切区 (540px)
          </div>
          <div class="absolute inset-y-0 left-[28.7%] right-[28.7%] border-2 border-cyan-400 flex flex-col justify-between p-2 pointer-events-none">
            <div class="bg-cyan-500/90 text-slate-950 font-bold text-[10px] px-2 py-0.5 rounded self-center shadow">
              ✔ 微信默认 1:1 居中裁切保留区 (800×800)
            </div>
            <div class="text-cyan-300 text-[10px] font-mono text-center bg-slate-900/80 px-2 py-0.5 rounded self-center">
              注：微信后台支持用鼠标左右拖动此选框
            </div>
          </div>
        </div>

        <!-- 微信公众号后台发布问答指南 -->
        <div class="mt-4 p-4 rounded-xl bg-slate-950/80 border border-slate-800 text-xs space-y-2.5 text-slate-300">
          <div class="font-bold text-amber-400 flex items-center gap-1.5">
            <span>💡</span> 微信公众号后台 1:1 裁切机制与上传实操指南：
          </div>
          <div class="space-y-1.5 pl-2 border-l-2 border-amber-500/40">
            <p><strong>Q1：裁切位置是否可调？</strong></p>
            <p class="text-slate-400"><strong>答：完全可调！</strong> 在微信后台上传 2.35:1 原图后，弹出的裁切弹窗中，1:1 正方形选框默认居中，但可以用鼠标按住<strong>左右拖拽</strong>。如果向左拖拽到底，可以把标题“用 AI 干活的分水岭”全部囊括；但右侧的 3D 机械插头会被裁掉。</p>
            <p class="pt-1"><strong>Q2：是否可以预先裁切好，直接上传 1:1 正方形图片？</strong></p>
            <p class="text-slate-400"><strong>答：分两种发布场景：</strong><br>
            • <strong>多图文次条（第2条及以后）</strong>：微信后台<strong>原生支持</strong>直接上传独立的 1:1 正方形封面（已为你自动生成 <code class="text-cyan-400 bg-slate-900 px-1 py-0.5 rounded">cover_1x1.png</code>）；<br>
            • <strong>单篇图文 / 首条（头条）</strong>：微信官方 Web 编辑器实行“单图绑定裁切”，暂未开放原生单独上传 1:1 的按钮。但如果安装了<strong>壹伴助手 / 新媒体管家</strong>等公众号插件，后台就会增加“自定义分享图”选项，可直接上传专属 1:1 封面！</p>
          </div>
        </div>
      </div>
    </section>

    <!-- ==================== 视图 3: 移动端沉浸正文阅读 (iPhone 真实视口) ==================== -->
    <section id="view-reader" class="view-panel w-full flex justify-center">
      <!-- 仿真 iPhone 机身外壳 -->
      <div class="w-[390px] h-[820px] bg-black rounded-[48px] p-3 shadow-[0_25px_60px_-15px_rgba(0,0,0,0.8)] border-4 border-slate-800 flex flex-col relative overflow-hidden flex-shrink-0">
        
        <!-- 灵动岛 / 听筒 -->
        <div class="absolute top-4 left-1/2 -translate-x-1/2 w-28 h-6 bg-black rounded-full z-50 flex items-center justify-between px-3">
          <div class="w-2.5 h-2.5 rounded-full bg-slate-900"></div>
          <div class="w-2.5 h-2.5 rounded-full bg-blue-950/60"></div>
        </div>

        <!-- 内部屏幕容器 (纯白微信正文环境) -->
        <div class="w-full h-full bg-white rounded-[38px] overflow-hidden flex flex-col text-slate-900 select-text">
          
          <!-- 微信顶部导航状态栏 -->
          <div class="pt-8 pb-2.5 px-4 bg-white border-b border-slate-100 flex items-center justify-between text-slate-800 flex-shrink-0">
            <div class="flex items-center gap-3">
              <span class="text-base cursor-pointer">‹</span>
              <span class="text-xs font-semibold truncate max-w-[170px]">CC的思考笔记</span>
            </div>
            <div class="flex items-center gap-3 text-sm text-slate-600">
              <span>🎧</span>
              <span>🔍</span>
              <span>···</span>
            </div>
          </div>

          <!-- 可滚动文章正文区 -->
          <div class="flex-1 overflow-y-auto px-4 py-5 mobile-scroll">
            
            <!-- 微信原生唯一文章主标题 H1 -->
            <h1 class="text-[21px] font-bold text-slate-900 leading-[1.35] tracking-tight mb-3">
              {title}
            </h1>

            <!-- 微信原生元数据栏 (作者/公众号/原创/阅读时长/时间/IP) -->
            <div class="flex items-center flex-wrap gap-2 text-xs text-slate-400 mb-6 pb-2 border-b border-slate-100/80">
              <span class="text-blue-600 font-medium">{author_name}</span>
              <span class="text-slate-600">CC的思考笔记</span>
              <span class="bg-emerald-50 text-emerald-700 text-[10px] px-1.5 py-0.2 rounded border border-emerald-200/60">原创</span>
              <span class="text-slate-400">{read_time}</span>
              <span>2026-11-23</span>
              <span class="text-slate-400">广东</span>
            </div>

            <!-- 可选草稿元数据调试框 (默认隐藏) -->
            {draft_meta_html}

            <!-- 真实纯净正文 HTML (无重复标题、无内部草稿路径) -->
            <article class="wechat-article-body text-slate-800 text-[15.5px] leading-relaxed">
              {body_html}
            </article>

            <!-- 底部微信生态互动区 -->
            <div class="mt-12 pt-6 border-t border-slate-100 text-xs text-slate-400 space-y-4">
              <div class="flex items-center justify-between text-slate-500">
                <span>阅读 1.2万+</span>
                <span class="text-blue-600">分享 · 收藏</span>
              </div>
              <div class="flex items-center justify-around py-3 bg-slate-50 rounded-xl text-slate-600 font-medium">
                <div class="flex items-center gap-1.5 cursor-pointer hover:text-blue-600">
                  <span>👍</span> <span>点赞 428</span>
                </div>
                <div class="h-4 w-px bg-slate-200"></div>
                <div class="flex items-center gap-1.5 cursor-pointer hover:text-blue-600">
                  <span>⭐</span> <span>在看 196</span>
                </div>
              </div>
              <div class="pt-2 text-center text-[11px] text-slate-400">
                公众号后台排版效果已 100% 本地高保真渲染
              </div>
            </div>

          </div>

          <!-- iPhone 底部 Home 键横条 -->
          <div class="h-5 bg-white flex items-center justify-center flex-shrink-0">
            <div class="w-32 h-1 bg-slate-300 rounded-full"></div>
          </div>
        </div>
      </div>
    </section>

    <!-- ==================== 视图 4: PC 桌面端大屏阅读 ==================== -->
    <section id="view-desktop" class="view-panel hidden w-full max-w-4xl mx-auto">
      <div class="bg-white rounded-2xl shadow-2xl p-8 sm:p-14 text-slate-900 border border-slate-200">
        
        <!-- PC 顶部元信息 (唯一主标题) -->
        <div class="border-b border-slate-100 pb-6 mb-8">
          <h1 class="text-2xl sm:text-3xl font-bold text-slate-900 leading-tight mb-4">
            {title}
          </h1>
          <div class="flex items-center gap-3 text-sm text-slate-500">
            <span class="text-blue-600 font-medium">{author_name}</span>
            <span>CC的思考笔记</span>
            <span class="bg-emerald-50 text-emerald-700 text-xs px-2 py-0.5 rounded border border-emerald-200">微信原创</span>
            <span>{read_time}</span>
            <span>2026-11-23 20:30</span>
          </div>
        </div>

        <!-- PC 正文区 (677px 标准列宽，无重复标题，无草稿路径) -->
        <div class="max-w-[677px] mx-auto text-[16px] leading-[1.8] text-slate-800">
          {body_html}
        </div>
      </div>
    </section>

  </main>

  <script>
    function switchTab(tabKey) {{
      document.querySelectorAll('.view-panel').forEach(p => p.classList.add('hidden'));
      document.querySelectorAll('.tab-btn').forEach(btn => {{
        btn.classList.remove('bg-blue-600', 'text-white', 'shadow-sm');
        btn.classList.add('text-slate-300');
      }});

      const targetPanel = document.getElementById('view-' + tabKey);
      const targetTab = document.getElementById('tab-' + tabKey);
      if (targetPanel) targetPanel.classList.remove('hidden');
      if (targetTab) {{
        targetTab.classList.add('bg-blue-600', 'text-white', 'shadow-sm');
        targetTab.classList.remove('text-slate-300');
      }}
    }}

    function toggleSafeArea(checked) {{
      document.querySelectorAll('.safe-area-box').forEach(el => {{
        if (checked) {{
          el.classList.remove('hidden');
        }} else {{
          el.classList.add('hidden');
        }}
      }});
      const feedPanel = document.getElementById('view-feed');
      const sharePanel = document.getElementById('view-share');
      if (checked && feedPanel.classList.contains('hidden') && sharePanel.classList.contains('hidden')) {{
        switchTab('feed');
      }}
    }}

    function toggleDraftMeta(checked) {{
      const metaBox = document.getElementById('draftMetaBox');
      if (!metaBox) return;
      if (checked) {{
        metaBox.classList.remove('hidden');
      }} else {{
        metaBox.classList.add('hidden');
      }}
    }}

    const THUMB_DEDICATED = "{primary_1x1}";
    const THUMB_CENTER = "{center_square_base64}";

    function switchThumbnailMode(mode) {{
      const btnDedicated = document.getElementById('btn-thumb-dedicated');
      const btnCenter = document.getElementById('btn-thumb-center');
      const chatImg = document.getElementById('thumb-chat-img');
      const momentsImg = document.getElementById('thumb-moments-img');
      const tag = document.getElementById('thumb-mode-tag');

      if (mode === 'dedicated') {{
        btnDedicated.className = "px-3 py-1 rounded-lg bg-blue-600 text-white font-medium shadow-sm transition-all";
        btnCenter.className = "px-3 py-1 rounded-lg text-slate-400 hover:text-slate-200 transition-all";
        if (chatImg) chatImg.src = THUMB_DEDICATED;
        if (momentsImg) momentsImg.src = THUMB_DEDICATED;
        if (tag) {{
          tag.innerText = "专属定制 800×800";
          tag.className = "text-[11px] text-cyan-400 font-mono";
        }}
      }} else {{
        btnCenter.className = "px-3 py-1 rounded-lg bg-blue-600 text-white font-medium shadow-sm transition-all";
        btnDedicated.className = "px-3 py-1 rounded-lg text-slate-400 hover:text-slate-200 transition-all";
        if (chatImg) chatImg.src = THUMB_CENTER;
        if (momentsImg) momentsImg.src = THUMB_CENTER;
        if (tag) {{
          tag.innerText = "微信 2.35:1 居中强切";
          tag.className = "text-[11px] text-amber-400 font-mono";
        }}
      }}
    }}
  </script>
</body>
</html>
"""
    return html


def generate_article_preview(draft_dir_path: str, output_html_path: str = None) -> pathlib.Path:
    draft_dir = pathlib.Path(draft_dir_path).resolve()
    if not draft_dir.exists() or not draft_dir.is_dir():
        raise FileNotFoundError(f"Directory not found: {draft_dir}")
        
    # 查找 md 文件
    md_files = list(draft_dir.glob("*.md"))
    if not md_files:
        raise FileNotFoundError(f"No markdown files found in {draft_dir}")
    md_file = md_files[0]
    
    # 查找封面图片 (2.35:1)
    attachments_dir = draft_dir / "attachments"
    cover_candidates = [
        attachments_dir / f"cover_{md_file.stem}.png",
        attachments_dir / "cover.png",
        attachments_dir / "cover_单行纯白版备选.png"
    ]
    cover_path = None
    for p in cover_candidates:
        if p.exists():
            cover_path = p
            break
            
    if not cover_path:
        raise FileNotFoundError(f"No cover image found in {attachments_dir}")
        
    # 查找专属 1:1 正方形封面 (800x800)
    cover_1x1_candidates = [
        attachments_dir / f"cover_1x1_{md_file.stem}.png",
        attachments_dir / "cover_1x1.png",
    ]
    cover_1x1_path = None
    for p in cover_1x1_candidates:
        if p.exists():
            cover_1x1_path = p
            break

    # 查找 json 元数据
    json_path = draft_dir / f"{md_file.stem}.json"
    json_data = {}
    if json_path.exists():
        try:
            json_data = json.loads(json_path.read_text(encoding="utf-8"))
        except Exception:
            pass

    md_content = md_file.read_text(encoding="utf-8")
    
    # 严格对齐微信正式发布标准：提取元数据并剔除 H1 和草稿工作区元数据块
    meta, clean_body_md = extract_metadata_and_clean_body(md_content)
    if not meta["title"]:
        meta["title"] = md_file.stem
        
    # 转换纯净正文为微信富文本 HTML
    body_html = parse_markdown_to_wechat_html(clean_body_md, attachments_dir)
    
    # 图片转 base64
    cover_b64 = image_to_base64_data_uri(cover_path)
    center_square_b64 = crop_center_square_base64(cover_path)
    dedicated_1x1_b64 = image_to_base64_data_uri(cover_1x1_path) if cover_1x1_path else ""
    
    # 构建纯净仿真器 HTML
    simulator_html = build_full_simulator_html(
        meta=meta,
        cover_base64=cover_b64,
        center_square_base64=center_square_b64,
        body_html=body_html,
        raw_md_path=str(md_file),
        json_metadata=json_data,
        dedicated_1x1_base64=dedicated_1x1_b64
    )
    
    if not output_html_path:
        output_html_path = draft_dir / "wechat_preview.html"
    else:
        output_html_path = pathlib.Path(output_html_path).resolve()
        
    output_html_path.write_text(simulator_html, encoding="utf-8")
    print(f"[OK] WeChat Simulator Generated: {output_html_path}")
    return output_html_path


def main():
    parser = argparse.ArgumentParser(description="微信公众号多端实战本地预览仿真生成器")
    parser.add_argument("draft_dir", help="图文笔记草稿文件夹路径")
    parser.add_argument("--output", default=None, help="输出 HTML 路径 (默认位于草稿文件夹内 wechat_preview.html)")
    args = parser.parse_args()
    
    generate_article_preview(args.draft_dir, args.output)


if __name__ == "__main__":
    main()
