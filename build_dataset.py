# -*- coding: utf-8 -*-
"""
Build a Top-500 GitHub "Agent Skills" repository catalogue from live GitHub Search API.

Data policy: every number comes from the API response; nothing is fabricated.
Retrieved at 2026-12-06 (UTC+8). Search API unauthenticated limit = 10 req/min.
"""
import csv
import hashlib
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime

BASE = "https://api.github.com"
HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(HERE, "assets")
CACHE_DIR = os.path.join(ASSETS, "_cache")
os.makedirs(CACHE_DIR, exist_ok=True)

HEADERS = {
    "User-Agent": "agent-skills-catalog-builder/1.0",
    "Accept": "application/vnd.github+json",
    "X-GitHub-Api-Version": "2022-11-28",
}

# Candidate pool definition. Topic queries are high-precision; quoted
# name/description queries add repositories that never set a topic.
QUERIES = [
    "topic:agent-skills",
    "topic:claude-skills",
    "topic:ai-skills",
    "topic:antigravity-skills",
    "topic:codex-skills",
    "topic:skills",
    '"agent skills" in:name,description',
    '"claude skills" in:name,description',
]

TOP_N = 500
MIN_INTERVAL = 6.4  # seconds, keeps unauthenticated search under 10 req/min
_last_call = [0.0]


def throttle():
    elapsed = time.time() - _last_call[0]
    if elapsed < MIN_INTERVAL:
        time.sleep(MIN_INTERVAL - elapsed)
    _last_call[0] = time.time()


def api_get(url, tries=5):
    ck = os.path.join(CACHE_DIR, hashlib.md5(url.encode("utf-8")).hexdigest() + ".json")
    if os.path.exists(ck):
        with open(ck, "r", encoding="utf-8") as f:
            return json.load(f)
    for attempt in range(tries):
        throttle()
        req = urllib.request.Request(url, headers=HEADERS)
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            with open(ck, "w", encoding="utf-8") as f:
                json.dump(data, f)
            return data
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", "ignore")[:200]
            if exc.code in (403, 429):
                print(f"  rate limited ({exc.code}), backing off: {body}", flush=True)
                time.sleep(25)
                continue
            if exc.code == 422:
                print(f"  query rejected (422): {body}", flush=True)
                return None
            print(f"  HTTP {exc.code}: {body}", flush=True)
            if attempt == tries - 1:
                raise
            time.sleep(3)
        except Exception as exc:  # noqa: BLE001
            print(f"  network error: {exc}; retrying", flush=True)
            time.sleep(4)
    raise RuntimeError("API request failed after retries: " + url)


def search(query, page):
    qs = urllib.parse.urlencode({
        "q": query, "sort": "stars", "order": "desc",
        "per_page": 100, "page": page,
    })
    return api_get(f"{BASE}/search/repositories?{qs}")


SKILL_TOPIC_WORDS = (
    "skill", "skills", "agent-skills", "claude-skills", "ai-skills",
    "antigravity-skills", "codex-skills", "gemini-cli-skills",
    "opencode-skills", "claude-code-plugin", "cursor-rules",
)


def skill_topics(topics):
    return [t for t in topics if any(w in t for w in SKILL_TOPIC_WORDS)]


def classify(item, topics, hits):
    """Heuristic, non-official categorisation. Documented in the report."""
    name = (item.get("name") or "").lower()
    desc = (item.get("description") or "").lower()
    text = name + " " + desc
    owner = str(item.get("owner") or "").lower()
    blob = " ".join(topics) + " " + text

    official_owners = {
        "anthropics", "vercel-labs", "vercel", "google", "google-labs",
        "microsoft", "stripe", "cloudflare", "duckdb", "huggingface",
        "aws", "openai", "github", "sentry", "supabase",
    }
    if owner in official_owners:
        return "官方 / 大厂"
    if any(k in text for k in ("awesome", "curated", "collection", "list of",
                              "1000+", "catalog", "catalogue", "目录", "合集")):
        return "精选合集"
    if any(k in blob for k in ("memory", "rag", "context", "remember", "知识库")):
        return "记忆 / 上下文"
    if any(k in blob for k in ("design", "ui", "ux", "frontend", "css",
                              "tailwind", "landing", "art-direction", "视觉")):
        return "设计 / 前端"
    if any(k in blob for k in ("data", "sql", "duckdb", "analytics",
                              "research", "dataset", "分析", "数据")):
        return "数据 / 调研"
    if any(k in blob for k in ("security", "audit", "pentest", "vulnerab", "安全")):
        return "安全 / 审查"
    if any(k in blob for k in ("document", "writing", "markdown", "pdf",
                              "slide", "ppt", "docx", "文档")):
        return "文档 / 写作"
    if any(k in blob for k in ("framework", "methodology", "sdlc", "workflow",
                              "orchestrat", "superpowers", "方法论", "框架")):
        return "方法论 / 框架"
    if any(k in blob for k in ("code", "coding", "developer", "engineering",
                              "review", "debug", "test", "refactor", "cli",
                              "开发", "工程")):
        return "工程 / 编码"
    if any(k in blob for k in ("market", "seo", "copywriting", "pm", "product",
                              "business", "营销", "产品")):
        return "业务 / 运营"
    return "其他 / 通用"


def extract(item, query):
    topics = item.get("topics") or []
    lic = item.get("license") or {}
    return {
        "name": item.get("full_name") or "",
        "owner": (item.get("owner") or {}).get("login", ""),
        "repo": item.get("name") or "",
        "stars": int(item.get("stargazers_count") or 0),
        "forks": int(item.get("forks_count") or 0),
        "issues": int(item.get("open_issues_count") or 0),
        "language": item.get("language") or "",
        "license": lic.get("spdx_id") or "",
        "description": (item.get("description") or "").strip(),
        "url": item.get("html_url") or "",
        "homepage": item.get("homepage") or "",
        "topics": topics,
        "skill_topics": skill_topics(topics),
        "created_at": item.get("created_at") or "",
        "updated_at": item.get("updated_at") or "",
        "pushed_at": item.get("pushed_at") or "",
        "archived": bool(item.get("archived")),
        "fork": bool(item.get("fork")),
        "sources": [query],
    }


def main():
    pool = {}

    def add(items, query):
        new = 0
        for it in items:
            key = it.get("full_name")
            if not key:
                continue
            if key not in pool:
                pool[key] = extract(it, query)
                new += 1
            elif query not in pool[key]["sources"]:
                pool[key]["sources"].append(query)
        return new

    def threshold():
        ranked = sorted(pool.values(), key=lambda r: -r["stars"])
        return ranked[TOP_N - 1]["stars"] if len(ranked) >= TOP_N else 0

    print("Phase 1: first page of each query", flush=True)
    totals = {}
    for q in QUERIES:
        data = search(q, 1)
        if not data:
            continue
        totals[q] = data.get("total_count", 0)
        n = add(data.get("items", []), q)
        print(f"  {q}: total={totals[q]}, page1={len(data.get('items', []))}, new={n}, pool={len(pool)}", flush=True)

    print("Phase 2: adaptive pagination until page minimum falls below the Top-500 cutoff", flush=True)
    for q in QUERIES:
        page = 2
        while page <= 6:
            data = search(q, page)
            if not data or not data.get("items"):
                break
            items = data["items"]
            add(items, q)
            min_star = min(int(x.get("stargazers_count") or 0) for x in items)
            cut = threshold()
            print(f"  {q}: page{page}={len(items)}, minStar={min_star}, cut={cut}, pool={len(pool)}", flush=True)
            if cut and min_star < cut:
                break
            page += 1

    ranked = sorted(pool.values(), key=lambda r: (-r["stars"], r["name"].lower()))
    top = ranked[:TOP_N]
    for i, r in enumerate(top, 1):
        r["rank"] = i
        r["category"] = classify(r, r["topics"], r["skill_topics"])
        r["strong_match"] = bool(r["skill_topics"]) or "skill" in (r["repo"] + " " + r["description"]).lower()

    print(f"RESULT: unique pool={len(pool)}, top={len(top)}, "
          f"#1={top[0]['stars']}, #{TOP_N}={top[-1]['stars']}, "
          f"strong_match={sum(1 for r in top if r['strong_match'])}", flush=True)

    # ---- verify the original 20-item list ----
    print("Phase 3: verifying original 20 entries via core API", flush=True)
    with open(os.path.join(ASSETS, "github_skills.json"), "r", encoding="utf-8") as f:
        original = json.load(f)["skills"]
    verification = []
    for s in original:
        name = s["name"]
        url = f"{BASE}/repos/{name}"
        time.sleep(0.25)  # core API has a separate 60/h bucket from search
        req = urllib.request.Request(url, headers=HEADERS)
        rec = {"name": name, "claimed_stars": s.get("stars", ""), "exists": False,
               "actual_stars": None, "status": "not_found", "url": s.get("url", ""),
               "description": "", "archived": None}
        try:
            with urllib.request.urlopen(req, timeout=25) as resp:
                d = json.loads(resp.read().decode("utf-8"))
            rec.update({
                "exists": True, "status": "ok",
                "actual_stars": int(d.get("stargazers_count") or 0),
                "description": (d.get("description") or "")[:160],
                "archived": bool(d.get("archived")),
                "updated_at": d.get("updated_at") or "",
            })
        except urllib.error.HTTPError as e:
            rec["status"] = f"http_{e.code}"
        except Exception as e:  # noqa: BLE001
            rec["status"] = "error: " + str(e)[:80]
        verification.append(rec)
        print(f"  {name}: {rec['status']} / stars={rec['actual_stars']}", flush=True)

    # ---- write outputs ----
    retrieved = datetime.now().strftime("%Y-%m-%d %H:%M")
    meta = {
        "title": "GitHub Agent Skills 相关仓库 Top 500",
        "subtitle": "按 Star 数降序 · 实时检索",
        "retrieved_at": retrieved + " (UTC+8)",
        "source": "GitHub REST API v3 /search/repositories + /repos",
        "method": "8 组检索式（6 个 skills 类 topic + 2 个名称/描述精确短语）合并去重，按 stargazers_count 降序取前 500",
        "query_totals": totals,
        "unique_pool": len(pool),
        "note": "Star 为检索时实时值，会波动；分类为基于 topics/描述的自动归类，非官方分类；strong_match 表示命中 skills 类 topic 或名称/描述含 skill。",
    }

    dataset = {"meta": meta, "skills": top}
    with open(os.path.join(ASSETS, "skills_top500.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(dataset, f, ensure_ascii=False, indent=2)

    # data.js for the standalone page (no fetch, works from file://)
    with open(os.path.join(HERE, "data.js"), "w", encoding="utf-8", newline="\n") as f:
        f.write("window.SKILLS_DATA = ")
        json.dump(dataset, f, ensure_ascii=False, separators=(",", ":"))
        f.write(";\n")

    csv_path = os.path.join(ASSETS, "skills_top500.csv")
    with open(csv_path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["排名", "仓库", "Star", "Fork", "Issue", "主语言", "许可证",
                    "自动分类", "Skill类Topic", "强相关", "创建日期", "最后更新", "描述", "链接"])
        for r in top:
            w.writerow([r["rank"], r["name"], r["stars"], r["forks"], r["issues"],
                        r["language"], r["license"], r["category"],
                        ";".join(r["skill_topics"]), "是" if r["strong_match"] else "否",
                        r["created_at"][:10], r["updated_at"][:10],
                        r["description"], r["url"]])

    with open(os.path.join(ASSETS, "verification.json"), "w", encoding="utf-8") as f:
        json.dump({"retrieved_at": meta["retrieved_at"], "items": verification},
                  f, ensure_ascii=False, indent=2)

    print("DONE. wrote assets/skills_top500.json, assets/skills_top500.csv, "
          "assets/verification.json, data.js", flush=True)
    print("SUMMARY_JSON=" + json.dumps({
        "unique_pool": len(pool), "top": len(top),
        "top_star": top[0]["stars"], "cut_star": top[-1]["stars"],
        "strong": sum(1 for r in top if r["strong_match"]),
        "categories": {c: sum(1 for r in top if r["category"] == c)
                       for c in sorted({r["category"] for r in top})},
        "languages": {l: sum(1 for r in top if r["language"] == l)
                      for l in sorted({r["language"] for r in top if r["language"]})},
        "verified_ok": sum(1 for v in verification if v["exists"]),
        "verified_missing": [v["name"] for v in verification if not v["exists"]],
    }, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
