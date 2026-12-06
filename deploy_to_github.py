# -*- coding: utf-8 -*-
"""
把本项目推送到 GitHub 仓库 Michel-Yang/agent-skills-catalog 的 main 分支。

原理：通过本机 GitHub MCP 代理的 JSON-RPC 通道调用 push_files。
文件内容由本脚本从磁盘直接读取，不经由对话/上下文传递，因此可推送数 MB 的页面。

用法：
    python deploy_to_github.py --check            # 仅检测目标仓库是否存在
    python deploy_to_github.py --check --create   # 尝试创建仓库并检测
    python deploy_to_github.py                   # 分批推送全部文件
    python deploy_to_github.py --batch-kb 500    # 自定义单批大小上限(KB)

远端首页 index.html = 本地 static_data.html（下拉筛选版），供 GitHub Pages 直接访问。
排除 assets/_cache（API 响应缓存）与临时校验脚本。
"""
import argparse
import json
import os
import sys
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
OWNER = "Michel-Yang"
REPO = "agent-skills-catalog"
BRANCH = "main"
DESCRIPTION = "GitHub 热门 Agent Skills 清单 · 336 条去噪数据 · 按类目筛选的静态页面（每周日自动刷新）"

# (远端路径, 本地相对路径或 None；None 表示使用字面内容)
FILE_MAP = [
    ("README.md", "README.md"),
    ("index.html", "static_data.html"),
    ("static_data.html", "static_data.html"),
    ("static_data_full.html", "static_data_full.html"),
    ("index_search.html", "index.html"),
    ("top500_archive.html", "top500_archive.html"),
    ("data.js", "data.js"),
    ("assets/skills_clean.json", "assets/skills_clean.json"),
    ("assets/skills_clean.csv", "assets/skills_clean.csv"),
    ("assets/skills_top500.json", "assets/skills_top500.json"),
    ("assets/skills_top500.csv", "assets/skills_top500.csv"),
    ("assets/github_skills.json", "assets/github_skills.json"),
    ("assets/核验报告.md", "assets/核验报告.md"),
    ("assets/verification.json", "assets/verification.json"),
    ("build_dataset.py", "build_dataset.py"),
    ("refine_dataset.py", "refine_dataset.py"),
    ("clean_and_build.py", "clean_and_build.py"),
    ("build_static_page.py", "build_static_page.py"),
    ("build_site.py", "build_site.py"),
    ("site_template.html", "site_template.html"),
    ("catalog_template.html", "catalog_template.html"),
    ("styles.css", "styles.css"),
    ("app.jsx", "app.jsx"),
    ("tweaks-panel.jsx", "tweaks-panel.jsx"),
    ("package.json", "package.json"),
    ("package-lock.json", "package-lock.json"),
    (".gitignore", ".gitignore"),
    ("deploy_to_github.py", "deploy_to_github.py"),
]
LITERAL_FILES = [
    (".nojekyll", ""),
]


def mcp_client():
    cfg = json.loads(os.environ.get("CODEBUDDY_MCP_CONFIG", ""))
    gh = cfg["mcpServers"]["github"]
    base = dict(gh["headers"])
    base["Content-Type"] = "application/json"
    base["Accept"] = "application/json, text/event-stream"
    return gh["url"], base


URL, BASE = mcp_client()
_seq = [0]


def rpc(method, params, session=None, notify=False):
    _seq[0] += 1
    body = {"jsonrpc": "2.0", "method": method, "params": params}
    if not notify:
        body["id"] = _seq[0]
    headers = dict(BASE)
    if session:
        headers["Mcp-Session-Id"] = session
    req = urllib.request.Request(URL, data=json.dumps(body).encode("utf-8"),
                                 headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            return resp.status, dict(resp.headers), resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        return exc.code, dict(exc.headers), exc.read().decode("utf-8", "replace")


def parse(raw):
    raw = (raw or "").strip()
    if not raw:
        return {}
    if raw.startswith("data:") or "\ndata:" in raw or raw.startswith("event:"):
        for line in raw.splitlines():
            if line.startswith("data:"):
                payload = line[5:].strip()
                if payload and payload != "[DONE]":
                    return json.loads(payload)
        return {}
    return json.loads(raw)


def start_session():
    status, headers, raw = rpc("initialize", {
        "protocolVersion": "2024-11-05",
        "capabilities": {},
        "clientInfo": {"name": "workbuddy-local-deploy", "version": "1.0"},
    })
    if status != 200:
        raise RuntimeError(f"MCP initialize failed: HTTP {status}")
    session = None
    for key, value in headers.items():
        if key.lower() == "mcp-session-id":
            session = value
    rpc("notifications/initialized", {}, session=session, notify=True)
    return session


def call_tool(name, arguments, session):
    status, _, raw = rpc("tools/call", {"name": name, "arguments": arguments}, session=session)
    try:
        res = parse(raw)
    except Exception as exc:
        return False, f"HTTP {status} unparsable response: {type(exc).__name__} {raw[:160]}"
    if "error" in res:
        return False, json.dumps(res["error"], ensure_ascii=False)[:300]
    result = res.get("result") or {}
    texts = [c.get("text", "") for c in result.get("content", []) if c.get("type") == "text"]
    text = "\n".join(texts).strip()
    return (not result.get("isError", False)), (text or "OK")[:400]


def read_text(rel):
    with open(os.path.join(HERE, rel), "r", encoding="utf-8") as fh:
        return fh.read()


def collect_files():
    entries, missing = [], []
    for remote, local in FILE_MAP:
        path = os.path.join(HERE, local)
        if not os.path.exists(path):
            missing.append(local)
            continue
        entries.append((remote, read_text(local)))
    for remote, content in LITERAL_FILES:
        entries.append((remote, content))
    return entries, missing


def split_batches(entries, max_bytes):
    batches, cur, size = [], [], 0
    for remote, content in entries:
        n = len(content.encode("utf-8"))
        if cur and size + n > max_bytes:
            batches.append(cur)
            cur, size = [], 0
        cur.append({"path": remote, "content": content})
        size += n
    if cur:
        batches.append(cur)
    return batches


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="只检测仓库是否存在，不推送")
    ap.add_argument("--create", action="store_true", help="先尝试创建仓库")
    ap.add_argument("--batch-kb", type=int, default=700, help="单批大小上限(KB)，默认 700")
    args = ap.parse_args()

    session = start_session()

    if args.create:
        ok, out = call_tool("create_repository", {
            "name": REPO, "description": DESCRIPTION,
            "private": False, "autoInit": True,
        }, session)
        print(f"[CREATE] {'OK' if ok else 'FAILED'}: {out}")

    ok, out = call_tool("get_file_contents", {
        "owner": OWNER, "repo": REPO, "path": "README.md", "ref": BRANCH,
    }, session)
    empty = False
    if not ok:
        if "409" in out or "Git Repository is empty" in out or "empty" in out.lower():
            empty = True
            print(f"[CHECK] 仓库存在但为空（尚无 {BRANCH} 分支）：{OWNER}/{REPO}")
        else:
            print(f"[CHECK] 目标仓库 {OWNER}/{REPO} 尚不可用：{out}")
            print("        请在 https://github.com/new 新建公开空仓库后重跑本脚本。")
            return 2
    else:
        print(f"[CHECK] 仓库存在：{OWNER}/{REPO}@{BRANCH}")

    if args.check:
        print("[CHECK] 仅检测模式，未推送。")
        if empty:
            print("[CHECK] 提示：首次推送需创建初始提交；若返回 403，"
                  "说明连接器缺少 Contents 写权限。")
        return 0

    entries, missing = collect_files()
    if missing:
        print("[WARN] 跳过不存在的本地文件：", ", ".join(missing))
    total_bytes = sum(len(c.encode("utf-8")) for _, c in entries)
    batches = split_batches(entries, args.batch_kb * 1024)
    print(f"[PUSH] {len(entries)} 个文件 / {total_bytes:,} bytes / {len(batches)} 批")

    for idx, batch in enumerate(batches, 1):
        msg = (f"deploy: agent skills catalog ({idx}/{len(batches)})"
               if len(batches) > 1 else "deploy: agent skills catalog")
        ok, out = call_tool("push_files", {
            "owner": OWNER, "repo": REPO, "branch": BRANCH,
            "message": msg, "files": batch,
        }, session)
        print(f"  batch {idx}/{len(batches)} ({len(batch)} files): "
              f"{'OK' if ok else 'FAILED'} - {out[:160]}")
        if not ok:
            if "403" in out or "Resource not accessible by integration" in out:
                print("[ERROR] 连接器缺少写入权限（403 Resource not accessible by integration）。")
                print("        这不是仓库状态问题：请在 GitHub → Settings → Applications →")
                print("        对应 GitHub App → Configure 中确认：")
                print("        1) Repository access 包含本仓库（或改为 All repositories）；")
                print("        2) Permissions → Contents 为 Read and write。")
                print("        也可改用 PAT：设置 GITHUB_TOKEN 后运行 python deploy_via_pat.py")
            return 3

    print("[DONE] 推送完成。")
    print(f"       Pages 地址（在 Settings → Pages 启用后）："
          f"https://{OWNER.lower()}.github.io/{REPO}/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
