# -*- coding: utf-8 -*-
"""
Remove topic-only noise, then rebuild a category-search catalogue page that
visually and structurally follows the ORIGINAL zip (styles.css inline, archive
cards, class-code index, install/copy row, tweaks).

Cleaning rule (objective and reproducible):
  keep = (repo name or description contains "skill")  OR  (listed in the original 20-item zip)
The whitelist protects known-good entries that fell below the Top-500 star cutoff
or were not matched by any search expression.

Run order: build_dataset.py -> refine_dataset.py -> clean_and_build.py
"""
import csv
import json
import math
import os
import re
import shutil

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(HERE, "assets")


def load(name):
    with open(os.path.join(ASSETS, name), "r", encoding="utf-8") as f:
        return json.load(f)


# Map the data-driven categories onto the ORIGINAL zip's category vocabulary.
CAT_MAP = {
    "官方 / 大厂": "官方基准",
    "方法论 / 框架": "方法论框架",
    "精选合集": "精选合集",
    "工程 / 编码": "工程实战",
    "数据 / 调研": "调研分析",
    "文档 / 写作": "办公效率",
    "业务 / 运营": "营销运营",
    "设计 / 前端": "单点利器",
    "记忆 / 上下文": "单点利器",
    "安全 / 审查": "单点利器",
    "其他 / 通用": "其他 / 通用",
}
AUDIENCE_MAP = {
    "官方基准": "所有人", "方法论框架": "开发者/团队", "精选合集": "所有人",
    "工程实战": "开发者", "调研分析": "数据分析", "科研领域": "科研人员",
    "营销运营": "市场/运营", "办公效率": "产品/职能", "单点利器": "所有人",
    "工具链": "所有人", "其他 / 通用": "所有人",
}


def recategorize(r):
    base = CAT_MAP.get(r.get("category", ""), "其他 / 通用")
    if base != "其他 / 通用":
        return base
    blob = (r["repo"] + " " + (r.get("description") or "") + " " +
            " ".join(r.get("topics") or [])).lower()
    if any(k in blob for k in ("scientific", "biology", "chemistry", "medicine",
                               "drug", "bioinformatics", "genomics", "科研")):
        return "科研领域"
    if any(k in blob for k in ("npx skills", "installer", "skills-cli",
                               "skills-manager", "toolkit", "plugin-manager")):
        return "工具链"
    # Vertical themes found in the residual pool; keeps the category index usable.
    if any(k in blob for k in ("ppt", "slide", "deck", "presentation", "幻灯片", "演示文稿")):
        return "演示 / 幻灯片"
    if any(k in blob for k in ("video", "animation", "motion", "remotion", "视频", "动画")):
        return "视频 / 动画"
    if any(k in blob for k in ("diagram", "drawio", "mermaid", "flowchart",
                               "visualization", "图表", "图示", "architecture-diagram")):
        return "图表 / 图示"
    if any(k in blob for k in ("novel", "story", "writing", "copywriting",
                               "blog", "写作", "网文", "文案")):
        return "内容 / 写作"
    if any(k in blob for k in ("instagram", "youtube", "linkedin", "twitter",
                               "tiktok", "social-media", "社交")):
        return "社交 / 运营"
    if any(k in blob for k in ("ui-skills", "ui-design", "frontend", "tailwind",
                               "design-system", "art-direction")):
        return "设计 / 前端"
    if any(k in blob for k in ("quiz", "assessment", "exam", "tutorial", "course")):
        return "教育 / 学习"
    return "其他 / 通用"


def parse_claim(s):
    m = re.search(r"([\d.]+)\s*(万|千|k|w)?", str(s), re.I)
    if not m:
        return 0
    n = float(m.group(1))
    u = (m.group(2) or "").lower()
    if u in ("万", "w"):
        n *= 10000
    elif u in ("千", "k"):
        n *= 1000
    return round(n)


def main():
    top500 = load("skills_top500.json")
    original = load("github_skills.json")["skills"]
    verification = {v["name"]: v for v in load("verification.json")["items"]}

    explicit = [r for r in top500["skills"] if r.get("explicit_skill")]
    kept_names = {r["name"] for r in explicit}
    orig_by_name = {s["name"]: s for s in original}

    records = []
    # 1) explicit-skill entries from the Top-500 pool
    for r in explicit:
        o = orig_by_name.get(r["name"])
        cat = o["category"] if o else recategorize(r)
        records.append({
            "name": r["name"],
            "repo": r["repo"],
            "stars": r["stars"],
            "category": cat,
            "desc": o["desc"] if o else (r.get("description") or ""),
            "install": o["install"] if o else "npx skills add " + r["name"],
            "audience": o["audience"] if o else AUDIENCE_MAP.get(cat, "所有人"),
            "url": o["url"] if o else r["url"],
            "topics": r.get("topics") or [],
            "language": r.get("language") or "",
            "license": r.get("license") or "",
            "forks": r.get("forks", 0),
            "updated_at": r.get("updated_at") or "",
            "source": "原清单精选" if o else "检索新增",
        })

    # 2) whitelist: original entries that the explicit filter / search pool missed
    whitelist = []
    for o in original:
        if o["name"] in kept_names:
            continue
        v = verification.get(o["name"], {})
        stars = v.get("actual_stars")
        if stars is None:
            stars = parse_claim(o.get("stars", ""))
        records.append({
            "name": o["name"],
            "repo": o["name"].split("/")[-1],
            "stars": int(stars),
            "category": o["category"],
            "desc": o["desc"],
            "install": o["install"],
            "audience": o["audience"],
            "url": o["url"],
            "topics": [],
            "language": "",
            "license": "",
            "forks": 0,
            "updated_at": v.get("updated_at", ""),
            "source": "原清单精选",
        })
        whitelist.append(o["name"])

    # rank + logarithmic star scale (same visual logic as the original zip front-end)
    records.sort(key=lambda r: (-r["stars"], r["name"].lower()))
    vals = [max(r["stars"], 1) for r in records]
    lo, hi = math.log10(min(vals)), math.log10(max(vals))
    for i, r in enumerate(records, 1):
        r["rank"] = i
        pct = (math.log10(max(r["stars"], 1)) - lo) / (hi - lo or 1)
        r["scale"] = max(7, round(pct * 100))

    removed = sum(1 for r in top500["skills"] if r.get("topic_only"))
    meta = {
        "title": "GitHub 热门 Agent Skills 清单 · 分类检索",
        "retrieved_at": top500["meta"]["retrieved_at"],
        "total": len(records),
        "removed_noise": removed,
        "explicit_from_top500": len(explicit),
        "whitelist_added": len(whitelist),
        "categories": len({r["category"] for r in records}),
        "clean_rule": (
            "清洗规则：剔除 Top 500 中仅靠 topic 命中、名称/描述未出现 skill 的 "
            f"{removed} 条噪声；保留 {len(explicit)} 条明确含 skill 的仓库，"
            f"并用原清单白名单补回 {len(whitelist)} 条未进入检索池的已确认条目，共 {len(records)} 条。"
        ),
        "note": "Star 为 GitHub API 检索时实时值；分类沿用原压缩包类目体系自动归类；检索新增条目的安装命令为通用参考。",
    }
    dataset = {"meta": meta, "skills": records}

    with open(os.path.join(ASSETS, "skills_clean.json"), "w", encoding="utf-8") as f:
        json.dump(dataset, f, ensure_ascii=False, indent=2)
    with open(os.path.join(HERE, "data.js"), "w", encoding="utf-8") as f:
        f.write("window.SKILLS_DATA = ")
        json.dump(dataset, f, ensure_ascii=False, separators=(",", ":"))
        f.write(";\n")
    with open(os.path.join(ASSETS, "skills_clean.csv"), "w",
              encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["排名", "仓库", "Star", "类目", "适用人群", "来源", "主语言",
                    "许可证", "Fork", "安装命令", "描述", "链接", "最后更新"])
        for r in records:
            w.writerow([r["rank"], r["name"], r["stars"], r["category"], r["audience"],
                        r["source"], r["language"], r["license"], r["forks"],
                        r["install"], r["desc"], r["url"], r["updated_at"][:10]])

    # archive the previous Top-500 page before overwriting index.html
    old = os.path.join(HERE, "index.html")
    archive = os.path.join(HERE, "top500_archive.html")
    if os.path.exists(old) and not os.path.exists(archive):
        shutil.copyfile(old, archive)

    with open(os.path.join(HERE, "styles.css"), "r", encoding="utf-8") as f:
        css = f.read()
    with open(os.path.join(HERE, "catalog_template.html"), "r", encoding="utf-8") as f:
        tpl = f.read()
    payload = json.dumps(dataset, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    assert "__INLINE_STYLES__" in tpl and "/*__DATA__*/" in tpl
    html = tpl.replace("__INLINE_STYLES__", css).replace("/*__DATA__*/", payload)
    with open(old, "w", encoding="utf-8") as f:
        f.write(html)

    cats = {}
    for r in records:
        cats[r["category"]] = cats.get(r["category"], 0) + 1
    print(f"clean total={len(records)} | explicit={len(explicit)} | "
          f"whitelist={len(whitelist)} | removed_noise={removed}")
    print("star range:", records[0]["stars"], "->", records[-1]["stars"])
    print("categories:", json.dumps(cats, ensure_ascii=False, sort_keys=True))
    print("whitelist added:", ", ".join(whitelist))
    print("index.html chars:", len(html))
    print("outputs: assets/skills_clean.json, assets/skills_clean.csv, data.js, index.html, top500_archive.html")


if __name__ == "__main__":
    main()
