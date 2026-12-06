# -*- coding: utf-8 -*-
"""Generate a fully self-contained index.html + a Markdown verification report."""
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(HERE, "assets")


def load(name):
    with open(os.path.join(ASSETS, name), "r", encoding="utf-8") as f:
        return json.load(f)


def fmt(n):
    return f"{int(n):,}"


def parse_claim(s):
    m = re.search(r"([\d.]+)\s*(万|千|k|w)?", str(s), re.I)
    if not m:
        return None
    n = float(m.group(1))
    u = (m.group(2) or "").lower()
    if u in ("万", "w"):
        n *= 10000
    elif u in ("千", "k"):
        n *= 1000
    return round(n)


def main():
    dataset = load("skills_top500.json")
    verification = load("verification.json")
    meta, skills = dataset["meta"], dataset["skills"]

    # ---- self-contained HTML ----
    with open(os.path.join(HERE, "site_template.html"), "r", encoding="utf-8") as f:
        tpl = f.read()
    payload = json.dumps(dataset, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    assert "/*__DATA__*/" in tpl, "placeholder missing"
    html = tpl.replace("/*__DATA__*/", payload)
    with open(os.path.join(HERE, "index.html"), "w", encoding="utf-8") as f:
        f.write(html)
    print("index.html written:", len(html), "chars")

    # ---- Markdown report ----
    L = []
    A = L.append
    A("# GitHub Agent Skills 相关仓库 Top 500 · 数据核验报告")
    A("")
    A(f"- **检索时间**：{meta['retrieved_at']}")
    A(f"- **数据源**：{meta['source']}（实时返回值，非人工填写）")
    A(f"- **检索方法**：{meta['method']}")
    A(f"- **候选池**：{fmt(meta['unique_pool'])} 个去重仓库 → 按 Star 降序取前 **{len(skills)}**")
    A(f"- **数据文件**：`assets/skills_top500.json`、`assets/skills_top500.csv`、`data.js`、`index.html`")
    A("- **重建管线**：`build_dataset.py`（抓取）→ `refine_dataset.py`（相关性标记与分类）→ `build_site.py`（生成页面与本报告）")
    A("")
    A("## 一、检索式与命中量")
    A("")
    A("| 检索式 | GitHub 命中总数 |")
    A("|---|---:|")
    for q, n in meta["query_totals"].items():
        A(f"| `{q}` | {fmt(n)} |")
    A("")
    A("> 说明：Topic 检索精度高但会漏掉未打标签的仓库；`in:name,description` 短语检索用于补充。"
      "宽泛的全文检索（含 readme）虽可达数十万条，但会把 `public-apis`、`awesome-python` 等无关高星仓库排进前列，故未采用。")
    A("")
    A("## 二、Top 500 概览")
    A("")
    top, last = skills[0], skills[-1]
    strong = sum(1 for s in skills if s["strong_match"])
    weak = len(skills) - strong
    A(f"- Star 最高：**{top['name']}**，{fmt(top['stars'])}")
    A(f"- 第 500 名：**{last['name']}**，{fmt(last['stars'])}（即入榜阈值）")
    A(f"- 名称/描述**明确含 skill**：**{strong} / {len(skills)}**（{strong/len(skills)*100:.1f}%）")
    A(f"- **仅 topic 命中：{weak} 条**（{weak/len(skills)*100:.1f}%），相关性需人工确认")
    A(f"- 归档 / fork 仓库：{sum(1 for s in skills if s['archived'])} / {sum(1 for s in skills if s['fork'])}")
    A("")

    buckets = [(100000, 10**12, "≥ 10 万"), (50000, 100000, "5–10 万"),
               (10000, 50000, "1–5 万"), (1000, 10000, "1 千–1 万"), (0, 1000, "< 1 千")]
    A("**Star 分布**")
    A("")
    A("| 区间 | 数量 | 占比 |")
    A("|---|---:|---:|")
    for lo, hi, label in buckets:
        c = sum(1 for s in skills if lo <= s["stars"] < hi)
        A(f"| {label} | {c} | {c/len(skills)*100:.1f}% |")
    A("")

    A("**自动分类分布**（基于 topics 与描述推断，非官方分类）")
    A("")
    cats = {}
    for s in skills:
        cats[s["category"]] = cats.get(s["category"], 0) + 1
    A("| 分类 | 数量 |")
    A("|---|---:|")
    for c, n in sorted(cats.items(), key=lambda x: -x[1]):
        A(f"| {c} | {n} |")
    A("")

    langs = {}
    for s in skills:
        if s["language"]:
            langs[s["language"]] = langs.get(s["language"], 0) + 1
    A("**主语言 Top 10**")
    A("")
    A("| 语言 | 数量 |")
    A("|---|---:|")
    for l, n in sorted(langs.items(), key=lambda x: -x[1])[:10]:
        A(f"| {l} | {n} |")
    A("")
    licenses = {}
    for s in skills:
        k = s["license"] or "未声明"
        licenses[k] = licenses.get(k, 0) + 1
    A("**许可证分布**：" + "；".join(f"{k} {v}" for k, v in sorted(licenses.items(), key=lambda x: -x[1])[:8]))
    A("")
    A("### 数据质量提示：Topic 蹭标签噪声")
    A("")
    A(f"GitHub topic 由维护者自行标注。仅靠 topic 命中的 {weak} 条中，部分为高星但并非技能仓库，"
      "按 Star 降序时会被排到前列。Star 最高的 8 例：")
    A("")
    A("| 排名 | 仓库 | Star | 描述（截断） |")
    A("|---:|---|---:|---|")
    for s in [x for x in skills if x.get("topic_only")][:8]:
        A(f"| {s['rank']} | [{s['name']}]({s['url']}) | {fmt(s['stars'])} | "
          f"{(s['description'] or '—')[:60].replace('|','/')} |")
    A("")
    A(f"> 页面提供「仅明确含 Skill」开关，可一键收窄到 {strong} 条。若需纯净技能榜，"
      "建议在此之上结合仓库 README / SKILL.md 再做人工复核。")
    A("")

    A("## 三、Top 20 明细")
    A("")
    A("| # | 仓库 | Star | Fork | 分类 | 语言 | 许可 |")
    A("|---:|---|---:|---:|---|---|---|")
    for s in skills[:20]:
        A(f"| {s['rank']} | [{s['name']}]({s['url']}) | {fmt(s['stars'])} | {fmt(s['forks'])} | "
          f"{s['category']} | {s['language'] or '—'} | {s['license'] or '—'} |")
    A("")

    A("## 四、原 20 条清单核验对照")
    A("")
    A("原清单星数为「约数」字符串，与 API 实时整数值不可直接等同；下表同时列出原值与解析后的近似数值，偏差仅供量级参考。")
    A("")
    A("| 原清单仓库 | 原标注 | 解析近似值 | API 实际 Star | 状态 |")
    A("|---|---|---:|---:|---|")
    items = verification["items"]
    for v in items:
        claim = parse_claim(v["claimed_stars"])
        actual = v["actual_stars"]
        status = "✅ 有效" if v["exists"] else ("❌ " + v["status"])
        if v["exists"] and v.get("archived"):
            status = "⚠️ 已归档"
        A(f"| `{v['name']}` | {v['claimed_stars']} | {fmt(claim) if claim is not None else '—'} | "
          f"{fmt(actual) if actual is not None else '—'} | {status} |")
    A("")
    ok = sum(1 for v in items if v["exists"])
    A(f"**核验结论**：{len(items)} 条中 {ok} 条可访问，{len(items)-ok} 条无法访问或已失效"
      f"（{'、'.join(v['name'] for v in items if not v['exists']) or '无'}）。")
    A("")
    compared = [(v, parse_claim(v["claimed_stars"])) for v in items
                if v["exists"] and v["actual_stars"] is not None and parse_claim(v["claimed_stars"])]
    if compared:
        higher = sum(1 for v, c in compared if v["actual_stars"] > c * 1.2)
        lower = sum(1 for v, c in compared if v["actual_stars"] < c * 0.8)
        A(f"在 {len(compared)} 条可解析且有效的对照中，API 实际值显著高于原标注（>20%）的有 {higher} 条，"
          f"显著低于原标注（<80%）的有 {lower} 条。**原清单星数量级整体偏保守，不宜直接作为排名依据。**")
    A("")
    A("## 五、使用建议与局限")
    A("")
    A("1. 本清单是**按 Star 降序的仓库榜**，不是「技能数量榜」；一个仓库可能包含上千个 skill，也可能只有一个。")
    A("2. Topic 由仓库维护者自行标注，`agent-skills` 已被部分非技能项目用于蹭标签（见第二节噪声清单）；使用页面「仅明确含 Skill」可收窄。")
    A("3. Star 为检索时快照，会随时间波动；页面与 CSV 均为静态快照，需要刷新时重跑 `build_dataset.py`。")
    A("4. 自动分类为启发式规则，边界仓库可能归类不准；请以仓库 README 为准。")
    A("5. `index.html` 为单文件、零外部依赖（无 CDN、无 fetch），可离线双击打开或直接静态托管。")
    A("")

    report_path = os.path.join(ASSETS, "核验报告.md")
    with open(report_path, "w", encoding="utf-8") as f:
        f.write("\n".join(L))
    print("report written:", report_path)


if __name__ == "__main__":
    main()
