# -*- coding: utf-8 -*-
"""
Pipeline step 2: tighten relevance labels and re-classify with stricter rules.

Run order: build_dataset.py -> refine_dataset.py -> clean_and_build.py -> build_static_page.py -> deploy_via_api.py

Why this step exists: GitHub topics are maintainer-supplied. Sorting purely by
stars pulls in high-star projects that merely carry an `agent-skills`-style tag
(e.g. JavaGuide, dify, hyperframes). We therefore expose an objective,
reproducible flag: explicit_skill = repo name or description contains "skill".
"""
import csv
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(HERE, "assets")
DATA = os.path.join(ASSETS, "skills_top500.json")

OFFICIAL_OWNERS = {
    "anthropics", "vercel-labs", "vercel", "google", "google-labs",
    "microsoft", "stripe", "cloudflare", "duckdb", "huggingface",
    "aws", "openai", "github", "sentry", "supabase",
}


def is_explicit_skill(r):
    """Objective, reproducible: does the repo name or description say 'skill'?"""
    return "skill" in (r["repo"] + " " + (r["description"] or "")).lower()


def classify(r):
    """Stricter heuristic than build_dataset.py: English-only keywords, no loose
    Chinese substrings (which caused e.g. '数据库' -> '数据/调研' false hits)."""
    desc = (r["description"] or "").lower()
    text = r["repo"].lower() + " " + desc
    blob = text + " " + " ".join(t.lower() for t in (r["topics"] or []))
    owner = (r["owner"] or "").lower()

    if owner in OFFICIAL_OWNERS:
        return "官方 / 大厂"
    if any(k in text for k in ("awesome", "curated", "collection", "catalog",
                               "catalogue", "list of", "1000+")):
        return "精选合集"
    if any(k in blob for k in ("framework", "methodology", "sdlc", "workflow",
                               "orchestration", "superpowers", "agent-harness")):
        return "方法论 / 框架"
    if any(k in blob for k in ("memory", "rag", "long-term-memory",
                               "context-management", "knowledge-graph")):
        return "记忆 / 上下文"
    if any(k in blob for k in ("ui-design", "frontend", "tailwind",
                               "landing-page", "design-system", "art-direction",
                               "design-vocabulary")):
        return "设计 / 前端"
    if any(k in blob for k in ("duckdb", "data-analysis", "data-science",
                               "analytics", "dataset", "sql-query")):
        return "数据 / 调研"
    if any(k in blob for k in ("security", "pentest", "vulnerability", "audit-log")):
        return "安全 / 审查"
    if any(k in blob for k in ("documentation", "copywriting", "markdown",
                               "slides", "docx", "pdf-generation")):
        return "文档 / 写作"
    if any(k in blob for k in ("developer", "coding", "code-review", "debug",
                               "refactor", "cli", "engineering", "testing",
                               "reverse-engineering")):
        return "工程 / 编码"
    if any(k in blob for k in ("marketing", "seo", "product-management")):
        return "业务 / 运营"
    return "其他 / 通用"


def main():
    with open(DATA, "r", encoding="utf-8") as f:
        dataset = json.load(f)
    skills = dataset["skills"]

    for r in skills:
        r["explicit_skill"] = is_explicit_skill(r)
        r["strong_match"] = r["explicit_skill"]   # now a meaningful filter
        r["topic_only"] = not r["explicit_skill"]
        r["category"] = classify(r)

    dataset["meta"]["refine_note"] = (
        "explicit_skill = 仓库名或描述含 skill（客观可复现）；strong_match 与之等同；"
        "topic_only 表示仅靠 topic 命中、需人工确认相关性。分类规则见 refine_dataset.py。"
    )

    with open(DATA, "w", encoding="utf-8", newline="\n") as f:
        json.dump(dataset, f, ensure_ascii=False, indent=2)
    with open(os.path.join(HERE, "data.js"), "w", encoding="utf-8", newline="\n") as f:
        f.write("window.SKILLS_DATA = ")
        json.dump(dataset, f, ensure_ascii=False, separators=(",", ":"))
        f.write(";\n")

    with open(os.path.join(ASSETS, "skills_top500.csv"), "w",
              encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["排名", "仓库", "Star", "Fork", "Issue", "主语言", "许可证",
                    "自动分类", "Skill类Topic", "明确含Skill", "仅Topic命中",
                    "创建日期", "最后更新", "描述", "链接"])
        for r in skills:
            w.writerow([r["rank"], r["name"], r["stars"], r["forks"], r["issues"],
                        r["language"], r["license"], r["category"],
                        ";".join(r["skill_topics"]), "是" if r["explicit_skill"] else "否",
                        "是" if r["topic_only"] else "否",
                        r["created_at"][:10], r["updated_at"][:10],
                        r["description"], r["url"]])

    exp = sum(1 for r in skills if r["explicit_skill"])
    cats = {}
    for r in skills:
        cats[r["category"]] = cats.get(r["category"], 0) + 1
    print(f"refined: {len(skills)} rows; explicit_skill={exp}; topic_only={len(skills)-exp}")
    print("categories:", json.dumps(cats, ensure_ascii=False, sort_keys=True))
    print("top topic-only noise samples:")
    for r in [x for x in skills if x["topic_only"]][:10]:
        print(f"  #{r['rank']} {r['name']} ({r['stars']:,}) - {(r['description'] or '')[:60]}")


if __name__ == "__main__":
    main()
