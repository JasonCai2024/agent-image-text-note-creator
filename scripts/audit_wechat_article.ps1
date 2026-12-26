<#
  audit_wechat_article.ps1 — 微信公众号长文“形”层确定性自检脚本
  用途：在送交网页版 Gemini Neon 外审之前，1 秒机械清零所有“形”层面规范项：
        1. Canonical MD 头部物理结构契约 & H1<=64 字符 / author<=8 字符
        2. 篇幅估算 & 超过 60 字难句扫描
        3. H2 数字徽标格式 (## 01) 与汉字数区间 (8~18)
        4. 极客排版标记 (Callout / 反引号闭合 / 代码块闭合 / 列表前置空行)
        5. 内部战略词与短视频残留语境拦截
        6. AI 八股套话 & 平台高危禁词 / 推广参数扫描
        7. 引用图片物理文件存在性核验

  用法：
    powershell -ExecutionPolicy Bypass -File audit_wechat_article.ps1 -Path "D:\...\文章.md"
    powershell -ExecutionPolicy Bypass -File audit_wechat_article.ps1 -Path "..." -Save
#>

param(
  [Parameter(Mandatory = $true)][string]$Path,
  [ValidateSet('wechat', 'feishu')][string]$Mode = 'wechat',
  [switch]$Save,
  [int]$MaxSentenceHan = 60,
  [int]$ReadCharsPerMin = 450
)

$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

$out = New-Object System.Collections.Generic.List[string]
function W([string]$s) { $out.Add($s) }

$redCount = 0
$warnCount = 0
function Fail([string]$msg) { $script:redCount++; W "    🔴 [必改] $msg" }
function Warn([string]$msg) { $script:warnCount++; W "    🟡 [提示] $msg" }
function Pass([string]$msg) { W "    ✅ $msg" }

if (-not (Test-Path -LiteralPath $Path)) { throw "文件不存在: $Path" }
$fileItem = Get-Item -LiteralPath $Path
$docDir = $fileItem.DirectoryName
$raw = [System.IO.File]::ReadAllText($Path, [System.Text.Encoding]::UTF8)
$lines = $raw -split "\r?\n"

function HanCount([string]$s) { return [regex]::Matches($s, '[\u4e00-\u9fff]').Count }

# 分离头部与正文（按第一个独立 '---' 行切分），同时剔除代码块进行结构识别
$firstDivIdx = -1
for ($i = 0; $i -lt $lines.Count; $i++) {
  if ($lines[$i].Trim() -eq '---') {
    $firstDivIdx = $i
    break
  }
}

$headLines = if ($firstDivIdx -ge 0) { $lines[0..$firstDivIdx] } else { $lines[0..([Math]::Min(25, $lines.Count - 1))] }
$bodyLines = if ($firstDivIdx -ge 0 -and ($firstDivIdx + 1) -lt $lines.Count) { $lines[($firstDivIdx + 1)..($lines.Count - 1)] } else { $lines }

# 识别全文 H1 与 H2（跳过代码块内行）
$h1List = @()
$h2List = @()
$inCode = $false
$codeFenceCount = 0
for ($i = 0; $i -lt $lines.Count; $i++) {
  $t = $lines[$i].Trim()
  if ($t -match '^```') {
    $codeFenceCount++
    $inCode = -not $inCode
    continue
  }
  if ($inCode) { continue }
  if ($t -match '^#\s+(.+)$') {
    $h1List += [PSCustomObject]@{ Line = $i + 1; Text = $Matches[1].Trim() }
  } elseif ($t -match '^##\s+(.+)$') {
    $h2List += [PSCustomObject]@{ Line = $i + 1; Text = $Matches[1].Trim() }
  }
}

W "===== 长文图文笔记「形」层自检报告 (模式: $Mode) ====="
W "文件: $Path"
W "时间: $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')"
W ""

# ---------- [1] Canonical MD 头部契约与元数据限制 ----------
W "[1] Canonical MD 头部物理契约与平台元数据 (3.1 & 3.4)"
$nonEmptyTop = @()
for ($i = 0; $i -lt $lines.Count; $i++) {
  if ($lines[$i].Trim() -ne '') {
    $nonEmptyTop += [PSCustomObject]@{ Line = $i + 1; Text = $lines[$i].Trim() }
  }
  if ($nonEmptyTop.Count -ge 15) { break }
}

if ($Mode -eq 'feishu') {
  Pass "飞书知识库模式：不强制要求首行 2.35:1 公众号封面图占位"
} elseif ($nonEmptyTop.Count -gt 0 -and $nonEmptyTop[0].Text -match '^!\[') {
  Pass "第 $($nonEmptyTop[0].Line) 行为封面图占位（位于 H1 之前）"
} else {
  Fail "首非空行必须为封面图引用 (![[attachments/cover_xxx.jpg]] 或 ![cover](...))"
}

if ($h1List.Count -eq 1) {
  $h1Text = $h1List[0].Text
  $h1Chars = $h1Text.Length
  if ($h1Chars -le 64) {
    Pass "H1 主标题唯一（共 $h1Chars 字符 <= 64 字符上限）：$h1Text"
  } else {
    Fail "H1 主标题超过微信 64 字符上限（当前 $h1Chars 字符），发布时会被截断"
  }
} else {
  Fail "全文 H1 标题必须严格唯一（当前检测到 $($h1List.Count) 个）"
}

$headText = ($headLines -join "`n")
if ($firstDivIdx -lt 0) {
  Fail "缺少头部与正文隔离线 '---'"
} else {
  Pass "已检测到头部隔离线 '---'（第 $($firstDivIdx + 1) 行）"
}

if ($headText -match '>\s*\*\*作者\*\*[：:]\s*(.+)') {
  $rawAuthor = $Matches[1].Trim()
  $cleanAuthor = ($rawAuthor -replace '\s*[（(].*?[)）]', '').Trim()
  if ($cleanAuthor.Length -gt 8) {
    Fail "清洗后的作者名 '$cleanAuthor' 超过微信 API 8 字符限制（当前 $($cleanAuthor.Length) 字符）"
  } else {
    Pass "作者名字段合规（原文: '$rawAuthor' ➔ 清洗后: '$cleanAuthor'，$($cleanAuthor.Length) 字符 <= 8）"
  }
} else {
  Warn "头部 metadata 块建议补充 '> **作者**：CC'"
}

if ($headText -match '核心受众' -and $headText -match '一句话价值') {
  Pass "头部 metadata 包含 '核心受众' 与 '一句话价值'"
} elseif ($Mode -eq 'feishu' -and $headText -match '适合人群|核心受众' -and $headText -match '本篇目标|一句话价值') {
  Pass "飞书知识库模式：头部 metadata 已包含目标人群与核心目标"
} else {
  Fail "头部 metadata 必须紧邻 H1 并包含 '核心受众' 与 '一句话价值'"
}
W ""

# ---------- [2] 篇幅与长难句密度 ----------
W "[2] 篇幅估算与超长难句密度"
$cleanBodyLines = @()
$inCode = $false
foreach ($ln in $bodyLines) {
  $t = $ln.Trim()
  if ($t -match '^```') { $inCode = -not $inCode; continue }
  if ($inCode) { continue }
  if ($t -match '^!\[' -or $t -match '^https?://') { continue }
  $cleanBodyLines += $t
}
$cleanBodyText = ($cleanBodyLines -join "`n")
$bodyHan = HanCount $cleanBodyText
$readMins = [Math]::Max(1, [Math]::Round($bodyHan / $ReadCharsPerMin, 1))
W "    正文纯汉字: $bodyHan 字 | 预估阅读时长: 约 $readMins 分钟（按 $ReadCharsPerMin 字/分）"
if ($bodyHan -lt 800) {
  Warn "正文纯汉字低于 800 字，确认是否达到了公众号长文信息增量标准"
}

$longSents = @()
foreach ($ln in $cleanBodyLines) {
  if ($ln -match '^#{1,6}\s' -or $ln -eq '---' -or $ln -eq '') { continue }
  $plain = $ln -replace '<[^>]+>', '' -replace '`([^`]+)`', '$1' -replace '\*\*([^*]+)\*\*', '$1'
  $sents = $plain -split '[。！？；]'
  foreach ($s in $sents) {
    $st = $s.Trim()
    if ($st -eq '') { continue }
    $hc = HanCount $st
    if ($hc -gt $MaxSentenceHan) {
      $preview = if ($st.Length -gt 48) { $st.Substring(0, 48) + '…' } else { $st }
      $longSents += "$hc 字 | $preview"
    }
  }
}
if ($longSents.Count -eq 0) {
  Pass "无超过 $MaxSentenceHan 汉字的晦涩超长单句"
} else {
  Warn "发现 $($longSents.Count) 处单句超过 $MaxSentenceHan 汉字，建议拆分为短句："
  foreach ($ls in $longSents) { W "       - $ls" }
}
W ""

# ---------- [3] H2 目录大纲机械体检 ----------
W "[3] H2 目录大纲格式与字数检查 (3.1 & 3.4)"
if ($h2List.Count -eq 0) {
  Fail "未检测到任何 H2 (##) 章节标题"
} else {
  foreach ($h in $h2List) {
    $titleRaw = $h.Text
    $hasNum = $titleRaw -match '^\d{2}\s+(.+)$'
    $isAppendix = $titleRaw -match '^附录[一二三四五六七八九十\d]*[：:\s](.+)$'
    $titlePure = if ($hasNum -or $isAppendix) { $Matches[1].Trim() } else { $titleRaw }
    $han = HanCount $titlePure
    $hasEn = $titlePure -match '[A-Za-z0-9]'
    $maxLimit = if ($hasEn) { 20 } else { 18 }
    if (-not ($hasNum -or $isAppendix)) {
      Fail "L$($h.Line) H2 未以两位数字编号开头 (需如 '## 01 xxx' 或 '## 附录：xxx'): '$titleRaw'"
    } elseif ($han -lt 8 -or $han -gt $maxLimit) {
      Warn "L$($h.Line) H2 汉字数为 $han 字（规范区间 8~$maxLimit 汉字）: '$titleRaw'"
    } else {
      Pass "L$($h.Line) [$han 汉字] ## $titleRaw"
    }
  }
}
W ""

# ---------- [4] 极客排版标记与语法闭合完整性 ----------
W "[4] 极客排版标记与 Markdown 语法闭合 (3.4)"
if ($cleanBodyText -match '核心速览') { Pass "已配置开篇 '核心速览' Callout 卡片" } else { Warn "未检测到开篇 '核心速览' Callout 卡片" }
if ($cleanBodyText -match '写在最后') { Pass "已配置文末 '写在最后' Callout 卡片" } else { Warn "未检测到文末 '写在最后' Callout 卡片" }

if (($codeFenceCount % 2) -ne 0) {
  Fail "代码块标记 `````` 未成对闭合（共 $codeFenceCount 个），会导致大段文字错乱"
} else {
  Pass "代码块标记成对闭合（共 $($codeFenceCount / 2) 组）"
}

$inCode = $false
$unclosedBackticks = @()
$listNoBlank = @()
for ($i = 0; $i -lt $lines.Count; $i++) {
  $ln = $lines[$i]
  $t = $ln.Trim()
  if ($t -match '^```') { $inCode = -not $inCode; continue }
  if ($inCode) { continue }

  $btCount = ([regex]::Matches($ln, '`')).Count
  if (($btCount % 2) -ne 0) {
    $unclosedBackticks += "第 $($i + 1) 行反引号数量为奇数 ($btCount): $t"
  }

  if ($i -gt 0 -and ($t -match '^(\*|-|\d+\.)\s+')) {
    $prev = $lines[$i - 1].Trim()
    if ($prev -ne '' -and $prev -notmatch '^(\*|-|\d+\.)\s+' -and $prev -notmatch '^>' -and $prev -notmatch '^#{1,6}\s') {
      $listNoBlank += "第 $($i + 1) 行列表前缺少空行（紧接: $prev）"
    }
  }
}

if ($unclosedBackticks.Count -eq 0) { Pass "所有行内反引号成对闭合" }
else { foreach ($u in $unclosedBackticks) { Fail $u } }

if ($listNoBlank.Count -eq 0) { Pass "所有列表项前空行格式合规" }
else { foreach ($lb in $listNoBlank) { Warn $lb } }
W ""

# ---------- [5] 内部战略词与短视频残留语境红线 ----------
W "[5] 内部战略词与短视频残留语境扫描 (3.1)"
$internalWords = @('个人资产化', '能力节点', '能力中台', '经验复利', '数字资产', '上下文资产', '经验脱离个体', '经验固化', '私有知识节点')
$internalHits = @()
foreach ($w in $internalWords) {
  if ($cleanBodyText.Contains($w)) { $internalHits += $w }
}
if ($internalHits.Count -eq 0) {
  Pass "正文中未命中内部战略禁忌词"
} else {
  Fail "正文命中禁用内部战略词: $($internalHits -join '、')"
}

$videoPatterns = @('上一条视频', '上一期视频', '字幕里', '视频里说过', '第\d+期', '第\d+集', '点赞关注')
$videoHits = @()
foreach ($vp in $videoPatterns) {
  $m = [regex]::Matches($cleanBodyText, $vp)
  if ($m.Count -gt 0) { $videoHits += "$vp (x$($m.Count))" }
}
if ($videoHits.Count -eq 0) {
  Pass "无短视频残留语境词（可脱离视频独立阅读）"
} else {
  Warn "检测到疑似短视频语境词，请确认公众号读者可独立看懂: $($videoHits -join '、')"
}
W ""

# ---------- [6] AI 高频八股与平台风险词扫描 ----------
W "[6] AI 八股指纹词与平台风险词扫描"
$aiCliches = @('在当今数字化浪潮', '不可否认', '综上所述', '总而言之', '正如古人所言', '如同一把双刃剑', '鉴于此', '显而易见', '毫不夸张地说', '毋庸置疑')
$aiHits = @()
foreach ($ac in $aiCliches) {
  if ($cleanBodyText.Contains($ac)) { $aiHits += $ac }
}
if ($aiHits.Count -eq 0) {
  Pass "未命中典型 AI 八股高频套话"
} else {
  Warn "命中疑似 AI 套话词，建议在外审时重点替换为自然工程师表达: $($aiHits -join '、')"
}

$riskWords = @('100%保证', '稳赚', '必赚', '躺赚', '回本', '包教会', '加微信', '私信领取', '进群领取')
$riskHits = @()
foreach ($rw in $riskWords) {
  if ($raw.Contains($rw)) { $riskHits += $rw }
}
if ($riskHits.Count -eq 0) {
  Pass "未命中平台违禁绝对化用语或违禁引流词"
} else {
  Fail "命中平台高风险词，请核实移除: $($riskHits -join '、')"
}
if ($raw -match '\?ref=') {
  Warn "检测到 URL 带有推广参数 (?ref=)，请确认是否为创作者本人有意保留的推荐码链接"
}
W ""

# ---------- [7] 本地图片引用物理存在性核验 ----------
W "[7] 图片引用物理存在性核验"
$imgRefs = New-Object System.Collections.Generic.List[string]
foreach ($m in [regex]::Matches($raw, '!\[\[([^\]]+)\]\]')) {
  $imgRefs.Add($m.Groups[1].Value.Split('|')[0].Trim())
}
foreach ($m in [regex]::Matches($raw, '!\[[^\]]*\]\(([^)]+)\)')) {
  $p = $m.Groups[1].Value.Trim()
  if ($p -notmatch '^https?://') { $imgRefs.Add($p) }
}

if ($imgRefs.Count -eq 0) {
  Warn "未在文稿中检测到本地图片引用"
} else {
  foreach ($ref in $imgRefs) {
    $candidates = @(
      (Join-Path $docDir $ref),
      (Join-Path (Join-Path $docDir "attachments") $ref),
      (Join-Path (Join-Path $docDir "attachments") (Split-Path $ref -Leaf))
    )
    $found = $false
    foreach ($c in $candidates) {
      if (Test-Path -LiteralPath $c) { $found = $true; break }
    }
    if ($found) {
      Pass "图片存在: $ref"
    } elseif ($ref -match 'cover') {
      Warn "封面占位尚未落地实体文件（阶段五生成）: $ref"
    } else {
      Fail "正文引用图片不存在: $ref"
    }
  }
}
W ""

# ---------- [8] 形检总结裁决 ----------
W "=========================================="
W "形检汇总: 必改红线 (🔴) $redCount 处 | 提示建议 (🟡) $warnCount 处"
if ($redCount -eq 0) {
  W '结论: ✅ 本地「形」层校验 PASS！请向创作者输出上传清单与单代码块提示词，交底手动上传网页 Gemini 按《3.5》执行「义」层外审。'
} else {
  W '结论: ❌ 本地「形」层校验未通过，请先在本地清零上述 🔴 必改项，再交底送审！'
}
W "=========================================="

$reportText = $out -join "`r`n"
Write-Output $reportText

if ($Save) {
  $savePath = Join-Path $docDir ($fileItem.BaseName + "_形检报告.txt")
  [System.IO.File]::WriteAllText($savePath, $reportText, [System.Text.Encoding]::UTF8)
  Write-Output ""
  Write-Output "报告已保存: $savePath"
}

if ($redCount -gt 0) { exit 2 } else { exit 0 }
