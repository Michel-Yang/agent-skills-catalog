# -*- coding: utf-8 -*-
"""
把 assets/skills_clean.json 渲染为一个单文件静态 HTML 页面（类目筛选版）。

- 默认展示「精选合集」类目；若数据刷新后该类目消失，自动回退到条数最多的类目
- 336 条明细默认不铺开，改由下拉框按类目筛选后显示
- 数据仍全部以 HTML 标签写死（不做 JS 渲染），新增一段极简内联脚本只负责显隐
- 依旧零外部请求：无 CDN / 字体 / 图片 / fetch，可离线双击打开
- 打印内容跟随当前筛选结果
"""
import collections
import html
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "assets", "skills_clean.json")
OUT = os.path.join(HERE, "static_data.html")

TITLE = "GitHub 热门 Agent Skills 清单 · 类目筛选"
DEFAULT_CAT = "精选合集"  # 默认展示类目；数据刷新后若该类目消失，自动回退到条数最多的类目

CSS = r"""
:root{
  --paper:#e5e4db;--paper-2:#eeece4;--card:#fbfaf4;
  --ink:#191c18;--ink-2:#4c534a;--ink-3:#83897c;
  --line:rgba(25,28,24,.2);--line-soft:rgba(25,28,24,.11);
  --accent:#d8f24a;--accent-ink:#191c18;--accent-soft:rgba(216,242,74,.35);
  --mono:"IBM Plex Mono","SFMono-Regular",ui-monospace,Consolas,"Courier New",monospace;
  --sans:"Noto Sans SC","PingFang SC","Microsoft YaHei",system-ui,sans-serif;
  --serif:"Noto Serif SC","Songti SC","SimSun",serif;
  --gut:40px;
}
*{box-sizing:border-box}
html{-webkit-text-size-adjust:100%;scroll-behavior:smooth}
body{margin:0;background-color:var(--paper);
  background-image:linear-gradient(rgba(25,28,24,.035) 1px,transparent 1px),linear-gradient(90deg,rgba(25,28,24,.035) 1px,transparent 1px);
  background-size:34px 34px;color:var(--ink);font-family:var(--sans);font-size:15px;line-height:1.7;
  -webkit-font-smoothing:antialiased}
a{color:inherit}
::selection{background:var(--accent);color:var(--accent-ink)}
.shell{max-width:1280px;margin:0 auto;padding:0 var(--gut)}

/* 报头 */
.masthead{display:flex;align-items:center;justify-content:space-between;gap:16px;flex-wrap:wrap;
  padding:16px 0 14px;border-bottom:1px solid var(--ink);font-family:var(--mono);font-size:10.5px;
  letter-spacing:.14em;text-transform:uppercase;color:var(--ink-2)}
.mast-brand{display:flex;align-items:center;gap:10px;color:var(--ink);font-weight:600}
.mast-mark{width:13px;height:13px;background:var(--accent);border:1px solid var(--ink);display:inline-block}
.mast-meta{display:flex;gap:18px;flex-wrap:wrap}
.mast-meta b{font-weight:600;color:var(--ink)}

/* Hero */
.hero{display:grid;grid-template-columns:minmax(0,1fr) 300px;gap:48px;padding:52px 0 34px;align-items:end}
.eyebrow{display:flex;align-items:center;gap:10px;margin:0;font-family:var(--mono);font-size:10.5px;
  letter-spacing:.2em;text-transform:uppercase;color:var(--ink-3)}
.eyebrow::before{content:"";width:26px;height:1px;background:var(--ink)}
h1{margin:18px 0 0;font-family:var(--serif);font-weight:700;font-size:clamp(36px,5vw,66px);
  line-height:1.06;letter-spacing:-.015em}
h1 .line-2{display:block;margin-top:6px;font-family:var(--mono);font-weight:500;
  font-size:clamp(15px,1.7vw,23px);letter-spacing:.04em;color:var(--ink-2)}
.dek{margin:18px 0 0;max-width:760px;font-size:14.5px;color:var(--ink-2);line-height:1.9}
.dek b{color:var(--ink);font-weight:600}
.hero-side{border-left:1px solid var(--line);padding-left:22px;font-family:var(--mono);font-size:11px;
  color:var(--ink-2);line-height:2.1}
.hero-side b{display:block;color:var(--ink);font-size:10px;letter-spacing:.16em;text-transform:uppercase;
  border-bottom:1px solid var(--line);padding-bottom:8px;margin-bottom:10px}
.hero-side .hl{background:var(--accent-soft);padding:1px 4px}

/* 通用区块 */
.block{margin:0 0 46px}
.block-head{display:flex;align-items:baseline;gap:12px;border-bottom:1px solid var(--ink);
  padding-bottom:9px;margin-bottom:18px;flex-wrap:wrap}
.block-head h2{margin:0;font-family:var(--serif);font-size:23px;font-weight:700}
.block-head .code{font-family:var(--mono);font-size:10.5px;letter-spacing:.14em;color:var(--ink-3);
  text-transform:uppercase;margin-left:auto}
.block-head .code b{color:var(--ink);background:var(--accent-soft);padding:1px 5px;font-weight:600}

/* 统计卡片 */
.stat-grid{display:grid;grid-template-columns:repeat(6,minmax(0,1fr));gap:10px}
.stat{background:var(--card);border:1px solid var(--line);padding:16px 14px}
.stat .n{font-family:var(--mono);font-size:25px;font-weight:600;line-height:1.1;letter-spacing:-.02em}
.stat .l{font-family:var(--mono);font-size:9.5px;letter-spacing:.1em;text-transform:uppercase;
  color:var(--ink-3);margin-top:7px}
.stat.accent{background:var(--accent);border-color:var(--ink)}
.stat.accent .l{color:var(--ink-2)}

/* 分布表 */
.dist-wrap{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:22px}
.dist{width:100%;border-collapse:collapse;font-family:var(--mono);font-size:11px}
.dist caption{text-align:left;font-size:10px;letter-spacing:.14em;text-transform:uppercase;
  color:var(--ink-3);padding-bottom:8px}
.dist th,.dist td{border-bottom:1px solid var(--line-soft);padding:5px 2px;text-align:left}
.dist th{font-weight:500;color:var(--ink-2)}
.dist td:last-child{text-align:right;color:var(--ink);font-weight:600}
.dist .bar-cell{width:38%}
.dist .mini{height:5px;background:var(--line-soft);display:block}
.dist .mini i{display:block;height:5px;background:var(--accent);border-right:1px solid var(--ink)}

/* 下拉筛选栏 */
.filter-bar{position:sticky;top:0;z-index:30;background:var(--paper-2);
  border:1px solid var(--ink);padding:14px 18px;margin:0 0 18px;
  display:flex;align-items:center;gap:16px;flex-wrap:wrap;
  box-shadow:0 4px 0 rgba(25,28,24,.09)}
.filter-bar label{font-family:var(--mono);font-size:10.5px;letter-spacing:.14em;
  text-transform:uppercase;color:var(--ink-2);white-space:nowrap}
.filter-bar select{font-family:var(--mono);font-size:13px;color:var(--ink);
  background-color:var(--card);border:1px solid var(--ink);padding:9px 36px 9px 11px;
  min-width:270px;max-width:100%;cursor:pointer;appearance:none;-webkit-appearance:none;
  background-image:linear-gradient(45deg,transparent 50%,var(--ink) 50%),linear-gradient(135deg,var(--ink) 50%,transparent 50%);
  background-position:calc(100% - 17px) 52%,calc(100% - 12px) 52%;
  background-size:5px 5px,5px 5px;background-repeat:no-repeat}
.filter-bar select:hover{background-color:var(--accent-soft)}
.filter-bar select:focus{outline:2px solid var(--accent);outline-offset:1px}
.filter-hint{font-family:var(--mono);font-size:10px;color:var(--ink-3)}
.filter-count{font-family:var(--mono);font-size:11px;color:var(--ink-2);margin-left:auto;white-space:nowrap}
.filter-count b{color:var(--ink);font-size:15px}
.noscript-note{border:1px solid var(--ink);background:var(--accent);padding:12px 16px;
  margin:0 0 18px;font-size:13px}
.noscript-note code{font-family:var(--mono);background:var(--card);padding:1px 5px}
.empty-state{border:1px dashed var(--line);background:var(--card);padding:40px 24px;
  text-align:center;color:var(--ink-2);margin-bottom:26px}
.empty-state .mark{display:inline-block;width:18px;height:18px;background:var(--accent);
  border:1px solid var(--ink);margin-bottom:14px}
.empty-state h3{margin:0 0 10px;font-family:var(--serif);font-size:23px;color:var(--ink)}
.empty-state p{margin:0;font-size:13px;line-height:1.95}
.empty-state .k{font-family:var(--mono);background:var(--accent-soft);padding:1px 5px;color:var(--ink)}
[hidden]{display:none}

/* 类目分组 */
.cat{margin:0 0 52px;scroll-margin-top:88px}
.cat-head{display:flex;align-items:baseline;gap:14px;flex-wrap:wrap;
  border-bottom:2px solid var(--ink);padding:0 0 10px;margin-bottom:16px}
.cat-code{font-family:var(--mono);font-size:11px;letter-spacing:.12em;background:var(--ink);
  color:var(--accent);padding:3px 8px}
.cat-head h3{margin:0;font-family:var(--serif);font-size:27px;font-weight:700}
.cat-count{margin-left:auto;font-family:var(--mono);font-size:10.5px;color:var(--ink-3)}

/* 条目 */
.entries{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}
.entry{background:var(--card);border:1px solid var(--line);padding:15px 16px 13px;
  break-inside:avoid;page-break-inside:avoid}
.entry-top{display:flex;align-items:center;gap:9px;flex-wrap:wrap;
  border-bottom:1px solid var(--line-soft);padding-bottom:9px;margin-bottom:9px}
.rank{font-family:var(--mono);font-size:10px;color:var(--ink-3);min-width:28px}
.repo{font-family:var(--mono);font-size:13.5px;font-weight:600;text-decoration:none;
  border-bottom:1px solid var(--accent);word-break:break-all}
.repo:hover{background:var(--accent-soft)}
.repo .arrow{font-size:10px;color:var(--ink-3);border:0}
.stars{font-family:var(--mono);font-size:11.5px;font-weight:600;margin-left:auto;white-space:nowrap}
.badge{font-family:var(--mono);font-size:9px;padding:1px 5px;border:1px solid var(--line-soft);
  white-space:nowrap;color:var(--ink-3)}
.badge.orig{background:var(--accent);border-color:var(--ink);color:var(--ink)}
.desc{margin:0 0 9px;font-size:12.8px;line-height:1.75;color:var(--ink-2);min-height:2.6em}
.bar{height:4px;background:var(--line-soft);margin-bottom:10px}
.bar i{display:block;height:4px;background:var(--accent);border-right:1px solid var(--ink)}
.meta{display:flex;flex-wrap:wrap;gap:4px 12px;font-family:var(--mono);font-size:10px;color:var(--ink-2)}
.meta span{white-space:nowrap}
.meta em{font-style:normal;color:var(--ink-3);margin-right:4px}
.topics{display:flex;flex-wrap:wrap;gap:4px;margin-top:9px}
.topic{font-family:var(--mono);font-size:9px;border:1px solid var(--line-soft);padding:0 4px;
  line-height:1.7;color:var(--ink-3)}
.topic.hit{background:var(--accent-soft);border-color:var(--line);color:var(--ink)}
.install{margin-top:10px;border-top:1px dashed var(--line-soft);padding-top:8px;
  display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.install .k{font-family:var(--mono);font-size:9px;letter-spacing:.1em;color:var(--ink-3)}
.install code{font-family:var(--mono);font-size:10.5px;background:var(--paper-2);
  border:1px solid var(--line-soft);padding:2px 6px;word-break:break-all}
.install .hint{font-family:var(--mono);font-size:9px;color:var(--ink-3)}

/* 页脚 */
.foot{border-top:2px solid var(--ink);margin-top:20px;padding:24px 0 60px;
  font-size:12.5px;color:var(--ink-2);line-height:1.95}
.foot h4{font-family:var(--mono);font-size:10.5px;letter-spacing:.16em;text-transform:uppercase;
  color:var(--ink);margin:0 0 8px}
.foot ul{margin:0 0 18px;padding-left:20px}
.foot code{font-family:var(--mono);font-size:11px;background:var(--paper-2);padding:1px 4px}
.foot .stamp{font-family:var(--mono);font-size:10px;color:var(--ink-3);letter-spacing:.08em;
  border-top:1px solid var(--line-soft);padding-top:12px;margin-top:18px}

@media(max-width:980px){
  .stat-grid{grid-template-columns:repeat(3,minmax(0,1fr))}
  .dist-wrap{grid-template-columns:repeat(2,minmax(0,1fr))}
  .entries{grid-template-columns:1fr}
  .hero{grid-template-columns:1fr;gap:24px}
  .hero-side{border-left:0;border-top:1px solid var(--line);padding:16px 0 0}
  .filter-count{margin-left:0;width:100%}
}
@media(max-width:640px){
  :root{--gut:18px}
  .stat-grid{grid-template-columns:repeat(2,minmax(0,1fr))}
  .dist-wrap{grid-template-columns:1fr}
  .mast-meta{gap:10px}
  .filter-bar{gap:10px;padding:12px}
  .filter-bar select{min-width:0;width:100%}
  .block-head .code{margin-left:0;width:100%}
}
@media print{
  @page{margin:14mm}
  body{background:#fff;font-size:10px;line-height:1.5}
  .shell{max-width:none;padding:0}
  .no-print{display:none!important}
  .masthead,.hero{padding-top:10px;padding-bottom:10px}
  h1{font-size:34px}
  .entry{background:#fff;box-shadow:none;border:1px solid #bbb}
  .desc{font-size:10px;min-height:0}
  .entries{grid-template-columns:repeat(2,minmax(0,1fr));gap:6px}
  .cat{break-inside:auto}
  .cat-head{break-after:avoid}
  a{text-decoration:none;border:0}
}
"""

SCRIPT = r"""
(function(){
  var sel = document.getElementById('cat-select');
  var cats = Array.prototype.slice.call(document.querySelectorAll('.cat'));
  var countEl = document.getElementById('result-count');
  var emptyEl = document.getElementById('empty-state');
  var labelEl = document.getElementById('result-label');
  if(!sel || !cats.length){ return; }
  function apply(){
    var v = sel.value, shownCats = 0, shownRows = 0;
    for(var i=0;i<cats.length;i++){
      var c = cats[i];
      var on = (v === '__all__') || (c.getAttribute('data-cat') === v);
      c.hidden = !on;
      if(on){ shownCats++; shownRows += Number(c.getAttribute('data-count') || 0); }
    }
    var active = (v !== '__none__');
    emptyEl.hidden = active;
    if(active){
      countEl.innerHTML = '当前显示 <b>' + shownRows + '</b> / 336 条 · ' + shownCats + ' 个类目';
      labelEl.textContent = (v === '__all__') ? '全部类目' : v;
    } else {
      countEl.textContent = '尚未选择类目';
      labelEl.textContent = '未选择';
    }
  }
  sel.addEventListener('change', apply);
  apply();
})();
"""

SKELETON = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="description" content="GitHub 热门 Agent Skills 清单，按类目下拉筛选查看 336 条去噪后的真实仓库数据">
<title>__TITLE__</title>
<style>__CSS__</style>
</head>
<body>
<div class="shell">
__BODY__
</div>
<script>__SCRIPT__</script>
</body>
</html>
"""


def esc(value):
    return html.escape("" if value is None else str(value), quote=True)


def fmt(num):
    try:
        return f"{int(num):,}"
    except (TypeError, ValueError):
        return "—"


def day(value):
    value = str(value or "")
    return value[:10] if len(value) >= 10 else "—"


def counter_rows(counter, limit=8):
    items = counter.most_common(limit)
    top = items[0][1] if items else 1
    rows = []
    for key, val in items:
        pct = int(val / top * 100) if top else 0
        rows.append(
            '<tr><th>' + esc(key or "未标注") + '</th>'
            '<td class="bar-cell"><span class="mini"><i style="width:' + str(pct) + '%"></i></span></td>'
            '<td>' + fmt(val) + '</td></tr>'
        )
    return "\n".join(rows)


def main():
    with open(DATA, "r", encoding="utf-8") as fh:
        payload = json.load(fh)

    skills = payload["skills"]
    meta = payload.get("meta", {})
    total = len(skills)

    cat_counts = collections.Counter(s["category"] for s in skills)
    cat_order = [k for k, _ in cat_counts.most_common()]
    cat_code = {name: f"C-{i + 1:02d}" for i, name in enumerate(cat_order)}

    # 默认类目带防回退：每周数据刷新后若「精选合集」被自动归类规则改名，回退到最大类目
    default_cat = DEFAULT_CAT if DEFAULT_CAT in cat_counts else cat_order[0]
    default_count = cat_counts[default_cat]

    stars = [s["stars"] for s in skills]
    star_max, star_min = max(stars), min(stars)
    star_sum = sum(stars)
    star_median = sorted(stars)[total // 2]

    src = collections.Counter(s.get("source") for s in skills)
    lang = collections.Counter(s.get("language") or "未标注" for s in skills)
    lic = collections.Counter(s.get("license") or "未标注" for s in skills)
    audience = collections.Counter(s.get("audience") or "未标注" for s in skills)

    buckets = [
        ("≥ 100,000", lambda x: x >= 100000),
        ("50,000 – 99,999", lambda x: 50000 <= x < 100000),
        ("10,000 – 49,999", lambda x: 10000 <= x < 50000),
        ("1,000 – 9,999", lambda x: 1000 <= x < 10000),
        ("< 1,000", lambda x: x < 1000),
    ]
    star_dist = collections.OrderedDict(
        (label, sum(1 for x in stars if fn(x))) for label, fn in buckets
    )

    p = []
    A = p.append

    # ---------- 报头 ----------
    A('<header class="masthead">')
    A('  <div class="mast-brand"><span class="mast-mark"></span>Agent Skills Archive / 类目筛选卷</div>')
    A('  <div class="mast-meta">')
    A('    <span>数据源 <b>GitHub API</b></span>')
    A('    <span>检索 <b>' + esc(meta.get("retrieved_at", "—")) + '</b></span>')
    A('    <span>收录 <b>' + fmt(total) + ' 条</b></span>')
    A('    <span>版本 <b>STATIC / FILTERABLE</b></span>')
    A('  </div>')
    A('</header>')

    # ---------- Hero ----------
    A('<section class="hero">')
    A('  <div>')
    A('    <p class="eyebrow">Static Data Sheet · 类目筛选</p>')
    A('    <h1>GitHub 热门 Agent Skills 清单<span class="line-2">CATEGORY FILTER / ' + fmt(total) + ' ENTRIES</span></h1>')
    A('    <p class="dek">本页收录 <b>' + fmt(total) + ' 条</b>去噪后的真实仓库数据，按 <b>' +
      str(len(cat_order)) + ' 个类目</b>组织。<b>默认仅展示「' + esc(default_cat) + '」（' +
      fmt(default_count) + ' 条）</b>，从下方下拉框切换类目后，页面仅展示该类别的仓库、Star、描述、语言、许可、Topics 与安装命令。'
      '所有数值来自 <b>GitHub API 检索时的实时返回</b>，属静态快照，不会自动刷新。</p>')
    A('  </div>')
    A('  <aside class="hero-side">')
    A('    <b>本页性质 / Read Me</b>')
    A('    <div>· <span class="hl">单文件静态</span>：数据写死在 HTML 标签内</div>')
    A('    <div>· <span class="hl">默认「' + esc(default_cat) + '」</span>：下拉可随时切换</div>')
    A('    <div>· 仅一段内联脚本负责显隐，不渲染数据</div>')
    A('    <div>· 零外部请求：无 CDN / 字体 / 图片 / fetch</div>')
    A('    <div>· 可离线双击打开、可直接分发</div>')
    A('    <div>· 打印内容跟随当前筛选结果</div>')
    A('    <div>· 点击仓库名跳转 GitHub 原页</div>')
    A('  </aside>')
    A('</section>')

    # ---------- 一、数据概览 ----------
    A('<section class="block">')
    A('  <div class="block-head"><h2>一、数据概览</h2><span class="code">Overview / 01</span></div>')
    A('  <div class="stat-grid">')
    stats = [
        (fmt(total), "收录条目 Entries", True),
        (str(len(cat_order)), "类目 Categories", False),
        (fmt(star_max), "最高 Star", False),
        (fmt(star_min), "最低 Star", False),
        (fmt(star_median), "Star 中位数", False),
        (fmt(src.get("原清单精选", 0)), "原清单精选", False),
    ]
    for num, label, accent in stats:
        A('    <div class="stat' + (' accent' if accent else '') + '">'
          '<div class="n">' + num + '</div><div class="l">' + label + '</div></div>')
    A('  </div>')

    A('  <div class="dist-wrap" style="margin-top:26px">')
    A('    <table class="dist"><caption>Star 分档</caption><tbody>')
    for label, val in star_dist.items():
        A('      <tr><th>' + esc(label) + '</th><td class="bar-cell"><span class="mini">'
          '<i style="width:' + str(int(val / total * 100 * 2.4)) + '%"></i></span></td>'
          '<td>' + fmt(val) + '</td></tr>')
    A('      <tr><th>Star 合计</th><td class="bar-cell"></td><td>' + fmt(star_sum) + '</td></tr>')
    A('    </tbody></table>')
    A('    <table class="dist"><caption>主语言 Top 8</caption><tbody>')
    A(counter_rows(lang))
    A('    </tbody></table>')
    A('    <table class="dist"><caption>许可证 Top 8</caption><tbody>')
    A(counter_rows(lic))
    A('    </tbody></table>')
    A('  </div>')

    A('  <div class="dist-wrap" style="margin-top:24px">')
    A('    <table class="dist"><caption>数据来源</caption><tbody>')
    for key, val in src.most_common():
        A('      <tr><th>' + esc(key) + '</th><td class="bar-cell"><span class="mini">'
          '<i style="width:' + str(int(val / total * 100)) + '%"></i></span></td>'
          '<td>' + fmt(val) + '</td></tr>')
    A('    </tbody></table>')
    A('    <table class="dist"><caption>适用人群</caption><tbody>')
    A(counter_rows(audience, limit=8))
    A('    </tbody></table>')
    A('    <table class="dist"><caption>类目规模 Top 8</caption><tbody>')
    A(counter_rows(cat_counts, limit=8))
    A('    </tbody></table>')
    A('  </div>')
    A('</section>')

    # ---------- 二、类目筛选 ----------
    A('<section class="block">')
    A('  <div class="block-head"><h2>二、类目筛选</h2><span class="code">Filter / 02</span></div>')
    A('  <div class="filter-bar no-print">')
    A('    <label for="cat-select">选择类目 / CATEGORY</label>')
    A('    <select id="cat-select" aria-label="按类目筛选">')
    A('      <option value="__none__">— 请选择类目 —</option>')
    A('      <option value="__all__">全部类目（' + fmt(total) + ' 条）</option>')
    for cat in cat_order:
        selected = " selected" if cat == default_cat else ""
        A('      <option value="' + esc(cat) + '"' + selected + '>' + esc(cat) + '（' +
          fmt(cat_counts[cat]) + ' 条）</option>')
    A('    </select>')
    A('    <span class="filter-hint">默认展示「' + esc(default_cat) + '」，可随时切换</span>')
    A('    <span class="filter-count" id="result-count">当前显示 <b>' +
      fmt(default_count) + '</b> / ' + fmt(total) + ' 条 · 1 个类目</span>')
    A('  </div>')
    A('  <noscript><div class="noscript-note no-print">当前浏览器禁用了 JavaScript，类目筛选不可用（默认仍可见「' +
      esc(default_cat) + '」）。可打开同目录下的 <code>static_data_full.html</code> 查看全量静态清单。</div></noscript>')
    A('  <div class="empty-state no-print" id="empty-state" hidden>')
    A('    <span class="mark"></span>')
    A('    <h3>请从上方下拉框选择一个类目</h3>')
    A('    <p>共 ' + fmt(total) + ' 条、' + str(len(cat_order)) + ' 个类目；默认展示「' +
      esc(default_cat) + '」。<br>选择后下方仅显示该类目内容，也可选 <span class="k">全部类目</span> 查看完整清单。</p>')
    A('  </div>')
    A('</section>')

    # ---------- 三、筛选结果 ----------
    A('<section class="block">')
    A('  <div class="block-head"><h2>三、筛选结果</h2>'
      '<span class="code">Results / 03 · 当前 <b id="result-label">' + esc(default_cat) + '</b></span></div>')

    for idx, cat in enumerate(cat_order, 1):
        group = [s for s in skills if s["category"] == cat]
        group.sort(key=lambda x: -x["stars"])
        top_star = max(s["stars"] for s in group)
        hidden_attr = "" if cat == default_cat else " hidden"
        A('  <section class="cat" id="cat-' + str(idx) + '" data-cat="' + esc(cat) +
          '" data-count="' + str(len(group)) + '"' + hidden_attr + '>')
        A('    <div class="cat-head"><span class="cat-code">' + cat_code[cat] + '</span>'
          '<h3>' + esc(cat) + '</h3>'
          '<span class="cat-count">' + fmt(len(group)) + ' 条 · 组内最高 ★ ' + fmt(top_star) + '</span></div>')
        A('    <div class="entries">')

        for s in group:
            is_orig = s.get("source") == "原清单精选"
            A('      <article class="entry">')
            A('        <div class="entry-top">')
            A('          <span class="rank">#' + str(s.get("rank", 0)).zfill(3) + '</span>')
            A('          <a class="repo" href="' + esc(s.get("url", "")) + '" '
              'target="_blank" rel="noopener noreferrer">' + esc(s.get("name", "")) +
              '<span class="arrow"> ↗</span></a>')
            A('          <span class="stars">★ ' + fmt(s.get("stars", 0)) + '</span>')
            A('          <span class="badge' + (' orig' if is_orig else '') + '">' +
              esc(s.get("source", "")) + '</span>')
            A('        </div>')
            A('        <p class="desc">' + esc(s.get("desc") or "（仓库未提供描述）") + '</p>')
            A('        <div class="bar"><i style="width:' +
              str(max(2, min(100, int(s.get("scale", 0) or 0)))) + '%"></i></div>')
            A('        <div class="meta">')
            meta_items = [
                ("类目", s.get("category")),
                ("适用", s.get("audience")),
                ("语言", s.get("language") or "—"),
                ("许可", s.get("license") or "—"),
                ("Fork", fmt(s.get("forks", 0))),
                ("更新", day(s.get("updated_at"))),
            ]
            for k, v in meta_items:
                A('          <span><em>' + k + '</em>' + esc(v) + '</span>')
            A('        </div>')

            topics = s.get("topics") or []
            if topics:
                A('        <div class="topics">')
                for t in topics[:10]:
                    hit = " hit" if "skill" in str(t).lower() else ""
                    A('          <span class="topic' + hit + '">' + esc(t) + '</span>')
                if len(topics) > 10:
                    A('          <span class="topic">+' + str(len(topics) - 10) + '</span>')
                A('        </div>')

            install = s.get("install") or "见仓库 README"
            hint = "" if is_orig else '<span class="hint">通用参考 · 以仓库 README 为准</span>'
            A('        <div class="install"><span class="k">INSTALL</span>'
              '<code>' + esc(install) + '</code>' + hint + '</div>')
            A('      </article>')

        A('    </div>')
        A('  </section>')
    A('</section>')

    # ---------- 页脚 ----------
    A('<footer class="foot">')
    A('  <h4>四、口径与字段说明 / Methodology &amp; Notes</h4>')
    A('  <ul>')
    A('    <li><b>数据来源</b>：GitHub REST API <code>search/repositories</code> 与 <code>repos</code> 端点，'
      '检索时间 ' + esc(meta.get("retrieved_at", "—")) + '。Star / Fork / 更新时间均为该时刻返回值，属静态快照。</li>')
    A('    <li><b>清洗规则</b>：' + esc(meta.get("clean_rule", "")) + '</li>')
    A('    <li><b>收录范围</b>：剔除仅靠 topic 命中的 ' + fmt(meta.get("removed_noise", 0)) +
      ' 条噪声；保留明确含 skill 的 ' + fmt(meta.get("explicit_from_top500", 0)) +
      ' 条，并用原压缩包清单白名单补回 ' + fmt(meta.get("whitelist_added", 0)) + ' 条。</li>')
    A('    <li><b>类目</b>：沿用原压缩包的类目词汇，并对新增条目的 topics / 描述做自动归类；'
      '自动归类存在边界误判可能，仅供检索参考，非 GitHub 官方分类。</li>')
    A('    <li><b>安装命令</b>：标注「原清单精选」的条目沿用原始已确认命令；'
      '标注「检索新增」的条目为 <code>npx skills add &lt;owner/repo&gt;</code> 通用写法，执行前请以仓库 README 为准。</li>')
    A('    <li><b>星数刻度条</b>：以组内对数刻度归一化显示，用于视觉比较，不代表精确比例。</li>')
    A('    <li><b>筛选机制</b>：全部 ' + fmt(total) + ' 条明细均以 HTML 标签固化在页面中，'
      '默认仅显示「' + esc(default_cat) + '」类目（' + fmt(default_count) + ' 条），其余隐藏；'
      '下拉选择类目后由一段内联脚本切换显隐。该脚本不发起任何网络请求、不加载外部资源、不回传数据。'
      '打印 / 导出 PDF 时输出<b>当前筛选结果</b>；需完整数据卷请选择「全部类目」。</li>')
    A('    <li><b>离线与兼容</b>：单文件、零外部请求，双击即可离线打开；'
      '若浏览器禁用 JavaScript，筛选不可用（默认类目仍可见），可打开同目录 <code>static_data_full.html</code> 查看全量静态清单。</li>')
    A('  </ul>')
    A('  <div class="stamp">GENERATED FROM assets/skills_clean.json · ' + fmt(total) +
      ' ENTRIES · ' + str(len(cat_order)) + ' CATEGORIES · DEFAULT: ' + esc(default_cat) +
      ' · SINGLE FILE / ZERO EXTERNAL REQUESTS</div>')
    A('</footer>')

    output = (SKELETON.replace("__TITLE__", TITLE)
                      .replace("__CSS__", CSS)
                      .replace("__BODY__", "\n".join(p))
                      .replace("__SCRIPT__", SCRIPT))
    with open(OUT, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(output)

    print(f"[OK] {OUT}")
    print(f"     size = {os.path.getsize(OUT):,} bytes | entries = {total} | categories = {len(cat_order)}")
    print(f"     default category = {default_cat} ({default_count} rows)")
    print(f"     star range = {fmt(star_max)} -> {fmt(star_min)} | sum = {fmt(star_sum)}")
    print(f"     inline <script> = {output.count('<script')} | external refs = {output.count('@import')}")


if __name__ == "__main__":
    main()
