# -*- coding: utf-8 -*-
"""
生成 SEO 静态资产（全部本地文件、零外部依赖、可纳入每周刷新管线）：

  sitemap.xml      —— 首页 + 交互检索页 + 全量静态卷 + 17 个类目页
  robots.txt       —— 爬虫规则 + Sitemap 指向
  og-image.png     —— 1200x630 社交分享图（纯标准库 PNG 编码 + 点阵字体，无 Pillow）
  og-image.svg     —— 矢量版本（页面内可预览，主 OG 仍用 PNG，兼容各平台）
  cat/c-01.html…   —— 17 个独立类目落地页（独立 title/canonical/JSON-LD、内链、移动端适配）

设计要点：类目是同一份数据的不同视图。为避免「17 个内容雷同的 doorway 页面」，
每个类目页只收录该类目的条目并配独立描述与 ItemList，canonical 自引用；
首页 canonical 统一归集到 SITE_URL，消除 index.html / static_data.html 重复内容。
"""
import collections
import html
import json
import os
import re
import struct
import zlib
from datetime import datetime
from urllib.parse import quote

import site_config as CFG

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "assets", "skills_clean.json")
CAT_DIR = os.path.join(HERE, "cat")

# ---------------------------------------------------------------- 点阵字体
FONT = {
    " ": ["00000"] * 7,
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "B": ["11110", "10001", "10001", "11110", "10001", "10001", "11110"],
    "C": ["01111", "10000", "10000", "10000", "10000", "10000", "01111"],
    "D": ["11110", "10001", "10001", "10001", "10001", "10001", "11110"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "F": ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    "G": ["01111", "10000", "10000", "10111", "10001", "10001", "01111"],
    "H": ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    "I": ["11111", "00100", "00100", "00100", "00100", "00100", "11111"],
    "J": ["00111", "00010", "00010", "00010", "00010", "10010", "01100"],
    "K": ["10001", "10010", "10100", "11000", "10100", "10010", "10001"],
    "L": ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    "M": ["10001", "11011", "10101", "10101", "10001", "10001", "10001"],
    "N": ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    "P": ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
    "Q": ["01110", "10001", "10001", "10001", "10101", "10010", "01101"],
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    "U": ["10001", "10001", "10001", "10001", "10001", "10001", "01110"],
    "V": ["10001", "10001", "10001", "10001", "10001", "01010", "00100"],
    "W": ["10001", "10001", "10001", "10101", "10101", "11011", "10001"],
    "X": ["10001", "10001", "01010", "00100", "01010", "10001", "10001"],
    "Y": ["10001", "10001", "01010", "00100", "00100", "00100", "00100"],
    "Z": ["11111", "00001", "00010", "00100", "01000", "10000", "11111"],
    "0": ["01110", "10001", "10011", "10101", "11001", "10001", "01110"],
    "1": ["00100", "01100", "00100", "00100", "00100", "00100", "01110"],
    "2": ["01110", "10001", "00001", "00010", "00100", "01000", "11111"],
    "3": ["11110", "00001", "00001", "01110", "00001", "00001", "11110"],
    "4": ["00010", "00110", "01010", "10010", "11111", "00010", "00010"],
    "5": ["11111", "10000", "10000", "11110", "00001", "00001", "11110"],
    "6": ["01110", "10000", "10000", "11110", "10001", "10001", "01110"],
    "7": ["11111", "00001", "00010", "00100", "01000", "01000", "01000"],
    "8": ["01110", "10001", "10001", "01110", "10001", "10001", "01110"],
    "9": ["01110", "10001", "10001", "01111", "00001", "00001", "01110"],
    "-": ["00000", "00000", "00000", "11111", "00000", "00000", "00000"],
    "/": ["00001", "00001", "00010", "00100", "01000", "10000", "10000"],
    ".": ["00000", "00000", "00000", "00000", "00000", "01100", "01100"],
    ":": ["00000", "01100", "01100", "00000", "01100", "01100", "00000"],
    "+": ["00000", "00100", "00100", "11111", "00100", "00100", "00000"],
    "*": ["00000", "10101", "01110", "11111", "01110", "10101", "00000"],
    "#": ["01010", "01010", "11111", "01010", "11111", "01010", "01010"],
    "|": ["00100", "00100", "00100", "00100", "00100", "00100", "00100"],
    ">": ["01000", "00100", "00010", "00001", "00010", "00100", "01000"],
    "(": ["00010", "00100", "01000", "01000", "01000", "00100", "00010"],
    ")": ["01000", "00100", "00010", "00010", "00010", "00100", "01000"],
    ",": ["00000", "00000", "00000", "00000", "01100", "01100", "00100"],
}

PAPER = (229, 228, 219)
GRID = (219, 218, 209)
INK = (25, 28, 24)
INK2 = (76, 83, 74)
ACCENT = (216, 242, 74)
CARD = (251, 250, 244)


def _rect(buf, W, x, y, w, h, color):
    row = bytes(color) * w
    for yy in range(y, min(y + h, len(buf) // (W * 3))):
        off = (yy * W + x) * 3
        buf[off:off + w * 3] = row


def _text(buf, W, x, y, text, scale, color, gap=1):
    cur = x
    for ch in text.upper():
        glyph = FONT.get(ch, FONT[" "])
        for gy, row in enumerate(glyph):
            for gx, bit in enumerate(row):
                if bit == "1":
                    _rect(buf, W, cur + gx * scale, y + gy * scale, scale, scale, color)
        cur += (5 + gap) * scale
    return cur


def _png_chunk(tag, data):
    return (struct.pack(">I", len(data)) + tag + data +
            struct.pack(">I", zlib.crc32(tag + data) & 0xffffffff))


def write_og_png(path, total, cats, date_str):
    W, H = CFG.OG_IMAGE_W, CFG.OG_IMAGE_H
    buf = bytearray(W * H * 3)
    _rect(buf, W, 0, 0, W, H, PAPER)
    # 纸纹网格（与主站视觉一致）
    for gx in range(0, W, 34):
        _rect(buf, W, gx, 0, 1, H, GRID)
    for gy in range(0, H, 34):
        _rect(buf, W, 0, gy, W, 1, GRID)
    # 右上装饰方块
    _rect(buf, W, 1028, 58, 112, 112, ACCENT)
    _rect(buf, W, 1028, 58, 112, 2, INK)
    _rect(buf, W, 1028, 168, 112, 2, INK)
    _rect(buf, W, 1028, 58, 2, 112, INK)
    _rect(buf, W, 1138, 58, 2, 112, INK)
    # 顶部标记与眉题
    _rect(buf, W, 60, 62, 26, 26, ACCENT)
    _rect(buf, W, 60, 62, 26, 2, INK)
    _rect(buf, W, 60, 86, 26, 2, INK)
    _rect(buf, W, 60, 62, 2, 26, INK)
    _rect(buf, W, 84, 62, 2, 26, INK)
    _text(buf, W, 100, 66, "STATIC DATA SHEET / " + date_str[:4], 3, INK2)
    # 主标题
    _text(buf, W, 58, 158, "AGENT SKILLS", 12, INK)
    _rect(buf, W, 60, 272, 900, 9, ACCENT)
    # 副标题与规模
    _text(buf, W, 60, 316, "GITHUB HOT LIST", 6, INK2)
    _text(buf, W, 60, 404, f"{total} REPOS / {cats} CATEGORIES", 5, INK)
    # 底部信息带
    _rect(buf, W, 0, 548, W, 82, INK)
    _text(buf, W, 60, 566, "CATEGORY FILTER  *  GITHUB API  *  ZERO CDN", 3, ACCENT)
    _text(buf, W, 60, 594, "DATA SNAPSHOT " + date_str.replace("-", " / "), 2, PAPER)

    raw = b"".join(b"\x00" + bytes(buf[y * W * 3:(y + 1) * W * 3]) for y in range(H))
    png = (b"\x89PNG\r\n\x1a\n" +
           _png_chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)) +
           _png_chunk(b"IDAT", zlib.compress(raw, 9)) +
           _png_chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


def write_og_svg(path, total, cats, date_str):
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="630" viewBox="0 0 1200 630" role="img" aria-label="GitHub 热门 Agent Skills 清单封面：{total} 个仓库、{cats} 个类目">
<title>GitHub 热门 Agent Skills 清单 · {total} 个仓库 / {cats} 个类目</title>
<defs><pattern id="g" width="34" height="34" patternUnits="userSpaceOnUse"><path d="M34 0H0V34" fill="none" stroke="#dbdad1" stroke-width="1"/></pattern></defs>
<rect width="1200" height="630" fill="#e5e4db"/><rect width="1200" height="630" fill="url(#g)"/>
<rect x="60" y="62" width="26" height="26" fill="#d8f24a" stroke="#191c18" stroke-width="2"/>
<text x="100" y="82" font-family="monospace" font-size="17" letter-spacing="3" fill="#4c534a">STATIC DATA SHEET / {date_str[:4]}</text>
<text x="58" y="252" font-family="Georgia,serif" font-size="104" font-weight="700" letter-spacing="-2" fill="#191c18">Agent Skills</text>
<rect x="60" y="272" width="900" height="9" fill="#d8f24a"/>
<text x="60" y="358" font-family="monospace" font-size="42" letter-spacing="4" fill="#4c534a">GITHUB HOT LIST</text>
<text x="60" y="446" font-family="monospace" font-size="36" letter-spacing="2" fill="#191c18">{total} REPOS / {cats} CATEGORIES</text>
<rect x="1028" y="58" width="112" height="112" fill="#d8f24a" stroke="#191c18" stroke-width="2"/>
<rect x="0" y="548" width="1200" height="82" fill="#191c18"/>
<text x="60" y="586" font-family="monospace" font-size="20" letter-spacing="3" fill="#d8f24a">CATEGORY FILTER  *  GITHUB API  *  ZERO CDN</text>
<text x="60" y="614" font-family="monospace" font-size="15" letter-spacing="2" fill="#e5e4db">DATA SNAPSHOT {date_str}</text>
</svg>
"""
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(svg)
    return len(svg.encode("utf-8"))


# ---------------------------------------------------------------- 工具
def esc(v):
    return html.escape("" if v is None else str(v), quote=True)


def fmt(n):
    try:
        return f"{int(n):,}"
    except (TypeError, ValueError):
        return "—"


def jsq(v):
    return json.dumps("" if v is None else str(v), ensure_ascii=False).replace("<", "\\u003c")


def cat_slug(i):
    return f"c-{i:02d}"


def cat_page_url(i):
    return f"cat/{cat_slug(i)}.html"


CAT_CSS = """
:root{--paper:#e5e4db;--card:#fbfaf4;--ink:#191c18;--ink-2:#4c534a;--ink-3:#83897c;
--line:rgba(25,28,24,.2);--line-soft:rgba(25,28,24,.11);--accent:#d8f24a;
--mono:ui-monospace,Consolas,"Courier New",monospace;
--sans:system-ui,-apple-system,"PingFang SC","Microsoft YaHei",sans-serif;
--serif:"Songti SC","SimSun",serif}
*{box-sizing:border-box}
html{-webkit-text-size-adjust:100%;scroll-behavior:smooth}
body{margin:0;background:var(--paper);color:var(--ink);font-family:var(--sans);font-size:15px;line-height:1.75}
a{color:inherit}
:focus-visible{outline:2px solid var(--ink);outline-offset:2px}
.shell{max-width:1000px;margin:0 auto;padding:0 24px}
.skip{position:absolute;left:-9999px;background:var(--accent);border:1px solid var(--ink);padding:10px 16px}
.skip:focus{left:12px;top:12px}
.mast{display:flex;align-items:center;gap:12px;flex-wrap:wrap;padding:18px 0 14px;
border-bottom:1px solid var(--ink);font-family:var(--mono);font-size:11px;letter-spacing:.12em;color:var(--ink-2)}
.mast svg{flex:none}
.crumb{font-family:var(--mono);font-size:11px;color:var(--ink-3);margin:18px 0 0}
.crumb a{text-decoration:none;border-bottom:1px solid var(--line)}
h1{font-family:var(--serif);font-size:clamp(30px,5vw,48px);line-height:1.15;margin:16px 0 10px}
.lede{font-size:14px;color:var(--ink-2);line-height:1.9;max-width:760px;margin:0 0 8px}
.lede b{color:var(--ink)}
.nav{display:flex;flex-wrap:wrap;gap:6px;list-style:none;padding:0;margin:22px 0 30px}
.nav a{display:inline-flex;align-items:center;min-height:40px;padding:6px 11px;font-family:var(--mono);
font-size:11px;text-decoration:none;background:var(--card);border:1px solid var(--line-soft);color:var(--ink-2)}
.nav a:hover,.nav a[aria-current=page]{background:var(--accent);border-color:var(--ink);color:var(--ink)}
.nav a span{margin-left:7px;font-size:9px;color:var(--ink-3)}
.sec-h{display:flex;align-items:baseline;gap:12px;border-bottom:2px solid var(--ink);padding-bottom:8px;margin:0 0 16px}
.sec-h h2{font-family:var(--serif);font-size:21px;margin:0}
.sec-h .n{margin-left:auto;font-family:var(--mono);font-size:11px;color:var(--ink-3)}
ol.list{list-style:none;counter-reset:r;padding:0;margin:0}
ol.list li{counter-increment:r;background:var(--card);border:1px solid var(--line);padding:14px 16px;margin-bottom:10px;
content-visibility:auto;contain-intrinsic-size:auto 150px}
ol.list li::before{content:"#" counter(r,decimal-leading-zero);font-family:var(--mono);font-size:10px;color:var(--ink-3);margin-right:10px}
.row{display:flex;align-items:baseline;gap:10px;flex-wrap:wrap}
.row h3{margin:0;font-family:var(--mono);font-size:14px;font-weight:600;min-width:0;overflow-wrap:anywhere}
.row h3 a{text-decoration:none;border-bottom:1px solid var(--accent)}
.row h3 a:hover{background:var(--accent)}
.star{font-family:var(--mono);font-size:11.5px;font-weight:600;margin-left:auto;white-space:nowrap}
.desc{margin:8px 0;font-size:12.8px;color:var(--ink-2);line-height:1.75;overflow-wrap:anywhere}
.meta{display:flex;flex-wrap:wrap;gap:4px 14px;font-family:var(--mono);font-size:10px;color:var(--ink-2)}
.meta em{font-style:normal;color:var(--ink-3);margin-right:4px}
.install{margin-top:9px;font-family:var(--mono);font-size:10.5px;color:var(--ink-2);overflow-wrap:anywhere}
.install code{background:#eeece4;border:1px solid var(--line-soft);padding:2px 6px}
.foot{border-top:2px solid var(--ink);margin-top:36px;padding:22px 0 60px;font-size:12px;color:var(--ink-2);line-height:1.9}
.foot-links{display:flex;flex-wrap:wrap;gap:8px 18px;font-family:var(--mono);font-size:11px;margin-bottom:16px}
.foot-links a{text-decoration:none;border-bottom:1px solid var(--line)}
@media(max-width:640px){.shell{padding:0 16px}.nav a{min-height:44px;font-size:12px}
.star{margin-left:0;width:100%}h1{font-size:30px}}
@media(prefers-reduced-motion:reduce){html{scroll-behavior:auto}}
@media print{.nav,.skip{display:none!important}ol.list li{content-visibility:visible;break-inside:avoid}a{text-decoration:none;border:0}}
"""

CAT_SCRIPT = r"""
(function(){
  var EP=__ENDPOINT__;
  if(!EP)return;
  var dnt=(navigator.doNotTrack==='1'||window.doNotTrack==='1'||navigator.msDoNotTrack==='1');
  var out=false;try{out=localStorage.getItem('skills-analytics-optout')==='1';}catch(e){}
  if(dnt||out)return;
  var payload=JSON.stringify({p:location.pathname,c:__CAT__,r:document.referrer||'',t:document.title});
  try{
    if(navigator.sendBeacon){navigator.sendBeacon(EP+'/track',new Blob([payload],{type:'text/plain;charset=UTF-8'}));}
    else{fetch(EP+'/track',{method:'POST',body:payload,headers:{'Content-Type':'text/plain;charset=UTF-8'},keepalive:true,mode:'cors'}).catch(function(){});}
  }catch(e){}
})();
"""

_MARK_INLINE = (
    '<svg width="13" height="13" viewBox="0 0 13 13" role="img" '
    'aria-label="Agent Skills Archive 站点标记：荧光绿方块">'
    '<rect x=".5" y=".5" width="12" height="12" fill="#d8f24a" stroke="#191c18"/>'
    '<path d="M3 9.5 L6.5 3 L10 9.5" fill="none" stroke="#191c18" stroke-width="1.2"/></svg>'
)


def build_cat_page(i, cat, group, cat_order, cat_counts, total, date_str):
    """生成单个类目落地页：独立元数据、面包屑、ItemList JSON-LD、内链、统计埋点。"""
    slug = cat_slug(i)
    url = CFG.SITE_URL + cat_page_url(i)
    og = CFG.SITE_URL + CFG.OG_IMAGE
    n = len(group)
    top = max(s["stars"] for s in group)
    title = f"{cat} Agent Skills 仓库清单（{fmt(n)} 个）｜{CFG.SITE_NAME}"
    desc = (f"{cat}类目共 {fmt(n)} 个 GitHub Agent Skills 相关开源仓库，按 Star 降序排列，"
            f"含描述、主语言、许可证、Fork、更新时间与安装命令。数据来自 GitHub API {date_str} 实时检索，"
            f"可在主页按 {len(cat_order)} 个类目交叉筛选。")
    keywords = ", ".join([cat, "Agent Skills", "Claude Skills", "GitHub 仓库", "skills 清单", "开源技能"])

    ld_graph = [
        {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "首页", "item": CFG.SITE_URL},
            {"@type": "ListItem", "position": 2, "name": cat, "item": url},
        ]},
        {"@type": "CollectionPage", "@id": url + "#webpage", "url": url, "name": title,
         "description": desc, "inLanguage": "zh-CN", "dateModified": date_str,
         "isPartOf": {"@id": CFG.SITE_URL + "#website"},
         "mainEntity": {"@type": "ItemList", "numberOfItemListElements": n,
                        "itemListElement": [
                            {"@type": "ListItem", "position": k,
                             "item": {"@type": "SoftwareSourceCode",
                                      "name": s.get("name", ""),
                                      "codeRepository": s.get("url", ""),
                                      "description": (s.get("desc") or "")[:180]}}
                            for k, s in enumerate(group[:30], 1)]}},
    ]
    jsonld = json.dumps({"@context": "https://schema.org", "@graph": ld_graph},
                        ensure_ascii=False, separators=(",", ":"))
    jsonld = jsonld.replace("<", "\\u003c").replace("&", "\\u0026")

    L = [
        '<!DOCTYPE html>', '<html lang="zh-CN">', '<head>', '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">',
        '<meta name="color-scheme" content="light">',
        '<meta name="theme-color" content="#d8f24a">',
        f'<title>{esc(title)}</title>',
        f'<meta name="description" content="{esc(desc)}">',
        f'<meta name="keywords" content="{esc(keywords)}">',
        f'<meta name="author" content="{esc(CFG.SITE_AUTHOR)}">',
        '<meta name="robots" content="index,follow,max-snippet:-1,max-image-preview:large">',
        f'<link rel="canonical" href="{esc(url)}">',
        '<meta property="og:type" content="website">',
        f'<meta property="og:site_name" content="{esc(CFG.SITE_NAME)}">',
        '<meta property="og:locale" content="zh_CN">',
        f'<meta property="og:title" content="{esc(title)}">',
        f'<meta property="og:description" content="{esc(desc)}">',
        f'<meta property="og:url" content="{esc(url)}">',
        f'<meta property="og:image" content="{esc(og)}">',
        f'<meta property="og:image:type" content="{esc(CFG.OG_IMAGE_TYPE)}">',
        f'<meta property="og:image:width" content="{CFG.OG_IMAGE_W}">',
        f'<meta property="og:image:height" content="{CFG.OG_IMAGE_H}">',
        f'<meta property="og:image:alt" content="{esc(CFG.OG_IMAGE_ALT)}">',
        '<meta name="twitter:card" content="summary_large_image">',
        f'<meta name="twitter:title" content="{esc(title)}">',
        f'<meta name="twitter:description" content="{esc(desc)}">',
        f'<meta name="twitter:image" content="{esc(og)}">',
        f'<meta name="twitter:image:alt" content="{esc(CFG.OG_IMAGE_ALT)}">',
        f'<script type="application/ld+json">{jsonld}</script>',
        '<style>' + CAT_CSS.strip() + '</style>',
        '</head>', '<body>',
        '<a class="skip" href="#main">跳到主要内容</a>',
        '<div class="shell">',
        '<header class="mast">' + _MARK_INLINE +
        f'<span><a href="../" style="text-decoration:none">{esc(CFG.SITE_NAME)}</a></span>'
        f'<span style="margin-left:auto">CATEGORY {i:02d} / {len(cat_order)}</span></header>',
        '<nav class="crumb" aria-label="面包屑"><a href="../">首页</a> / ' + esc(cat) + '</nav>',
        '<main id="main">',
        f'<h1>{esc(cat)}</h1>',
        f'<p class="lede">本类目收录 <b>{fmt(n)} 个</b> GitHub Agent Skills 相关仓库，'
        f'组内最高 <b>★ {fmt(top)}</b>，按 Star 降序排列。'
        f'全部 {fmt(total)} 条数据来自 GitHub API {esc(date_str)} 实时检索，属静态快照。'
        f'可在<a href="../">主页</a>按 {len(cat_order)} 个类目交叉筛选，或使用 <code>?cat=</code> 参数直达。</p>',
        '<nav aria-label="全部类目"><ul class="nav">',
    ]
    for j, other in enumerate(cat_order, 1):
        cur = ' aria-current="page"' if other == cat else ""
        L.append(f'<li><a href="{cat_slug(j)}.html"{cur}>{esc(other)}'
                 f'<span>{fmt(cat_counts[other])}</span></a></li>')
    L += ['</ul></nav>',
          '<section aria-labelledby="list-h">',
          f'<div class="sec-h"><h2 id="list-h">仓库清单</h2><span class="n">{fmt(n)} ENTRIES</span></div>',
          '<ol class="list">']
    for s in group:
        L.append('<li><article>')
        L.append('<div class="row"><h3><a href="' + esc(s.get("url", "")) +
                 '" target="_blank" rel="noopener noreferrer">' + esc(s.get("name", "")) + '</a></h3>'
                 '<span class="star">★ ' + fmt(s.get("stars", 0)) + '</span></div>')
        L.append('<p class="desc">' + esc(s.get("desc") or "（仓库未提供描述）") + '</p>')
        L.append('<div class="meta">')
        for k, v in [("适用", s.get("audience")), ("语言", s.get("language") or "—"),
                     ("许可", s.get("license") or "—"), ("Fork", fmt(s.get("forks", 0))),
                     ("更新", str(s.get("updated_at") or "")[:10] or "—")]:
            L.append(f'<span><em>{k}</em>{esc(v)}</span>')
        L.append('</div>')
        L.append('<div class="install">INSTALL <code>' + esc(s.get("install") or "见仓库 README") + '</code></div>')
        L.append('</article></li>')
    L += ['</ol>', '</section>', '</main>',
          '<footer class="foot">',
          '<nav class="foot-links" aria-label="站点信息">',
          '<a href="../">返回主页</a>',
          '<a href="../sitemap.xml">站点地图</a>',
          '<a href="../robots.txt">爬虫规则</a>',
          f'<a href="{esc(CFG.REPO_URL)}">GitHub 仓库</a></nav>',
          f'<p>数据口径：GitHub REST API 实时检索快照（{esc(date_str)}），'
          '分类为基于 topics / 描述的自动归类，非 GitHub 官方分类；'
          '「检索新增」条目的安装命令为通用参考，请以仓库 README 为准。</p>',
          '<p>访问统计与隐私：' + (CFG.ANALYTICS_PRIVACY_NOTE if CFG.ANALYTICS_ENDPOINT
                            else '本页默认不采集任何访问数据、零外部请求。') + '</p>',
          '</footer>', '</div>',
          '<script>' + (CAT_SCRIPT.replace("__ENDPOINT__", jsq(CFG.ANALYTICS_ENDPOINT))
                        .replace("__CAT__", jsq(cat)) if CFG.ANALYTICS_ENDPOINT else '') + '</script>',
          '</body>', '</html>']
    return "\n".join(L)


def main():
    with open(DATA, "r", encoding="utf-8") as fh:
        payload = json.load(fh)
    skills = payload["skills"]
    meta = payload.get("meta", {})
    total = len(skills)
    date_str = str(meta.get("retrieved_at", ""))[:10] or datetime.now().strftime("%Y-%m-%d")

    cat_counts = collections.Counter(s["category"] for s in skills)
    cat_order = [k for k, _ in cat_counts.most_common()]
    os.makedirs(CAT_DIR, exist_ok=True)

    # 1) 分享图
    png_size = write_og_png(os.path.join(HERE, "og-image.png"), total, len(cat_order), date_str)
    svg_size = write_og_svg(os.path.join(HERE, "og-image.svg"), total, len(cat_order), date_str)

    # 2) 类目落地页（先清空失效的旧页，避免数据刷新后残留）
    for f in os.listdir(CAT_DIR):
        if re.fullmatch(r"c-\d{2}\.html", f):
            os.remove(os.path.join(CAT_DIR, f))
    made = []
    for i, cat in enumerate(cat_order, 1):
        group = [s for s in skills if s["category"] == cat]
        group.sort(key=lambda x: -x["stars"])
        page = build_cat_page(i, cat, group, cat_order, cat_counts, total, date_str)
        path = os.path.join(CAT_DIR, cat_slug(i) + ".html")
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(page)
        made.append((f"cat/{cat_slug(i)}.html", len(page.encode("utf-8")), len(group)))

    # 3) sitemap.xml
    urls = [
        (CFG.SITE_URL, "weekly", "1.0"),
        (CFG.SITE_URL + "index_search.html", "weekly", "0.6"),
        (CFG.SITE_URL + "static_data_full.html", "monthly", "0.4"),
    ] + [(CFG.SITE_URL + cat_page_url(i), "weekly", "0.7")
         for i in range(1, len(cat_order) + 1)]
    sm = ['<?xml version="1.0" encoding="UTF-8"?>',
          '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for loc, freq, pri in urls:
        sm += ['  <url>', f'    <loc>{esc(loc)}</loc>',
               f'    <lastmod>{esc(date_str)}</lastmod>',
               f'    <changefreq>{freq}</changefreq>',
               f'    <priority>{pri}</priority>', '  </url>']
    sm.append('</urlset>')
    with open(os.path.join(HERE, "sitemap.xml"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(sm) + "\n")

    # 4) robots.txt
    robots = "\n".join([
        "# GitHub 热门 Agent Skills 清单 · 爬虫规则",
        "User-agent: *",
        "Allow: /",
        "Disallow: /assets/_cache/",
        "Disallow: /assets/snapshots/",
        "",
        f"Sitemap: {CFG.SITE_URL}sitemap.xml",
        "",
    ])
    with open(os.path.join(HERE, "robots.txt"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(robots)

    print(f"[OK] sitemap.xml      : {len(urls)} URLs")
    print(f"[OK] robots.txt       : Sitemap -> {CFG.SITE_URL}sitemap.xml")
    print(f"[OK] og-image.png     : {png_size:,} bytes (1200x630, pure stdlib)")
    print(f"[OK] og-image.svg     : {svg_size:,} bytes")
    print(f"[OK] cat/*.html       : {len(made)} pages / "
          f"{sum(x[1] for x in made):,} bytes")
    print(f"     analytics = {'ENABLED' if CFG.ANALYTICS_ENDPOINT else 'DISABLED (zero external requests)'}")


if __name__ == "__main__":
    main()
