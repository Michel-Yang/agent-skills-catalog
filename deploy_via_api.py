# -*- coding: utf-8 -*-
"""
通过 GitHub REST API（api.github.com）把最终版产物同步到远程仓库并启用 Pages。

适用环境：本机代理对 github.com 的 git 端点可能不稳定、GitHub MCP 连接器写入
返回 403。因此部署统一走 api.github.com + Git Data API，单个 commit 完成
「新增/更新文件 + 删除远端多余文件」，并支持空仓库与已有 main 分支两种状态。

凭据优先级：环境变量 GITHUB_TOKEN > 本机 Git Credential Manager（持久化，
供每周日定时任务自动复用）。Token 仅存在于内存，不打印、不落盘、不写入仓库。

用法：
    python deploy_via_api.py                  # 同步文件 + 启用 Pages
    python deploy_via_api.py --verify-only    # 仅校验凭据与仓库状态
    python deploy_via_api.py --skip-pages     # 只同步文件，不动 Pages 设置
    python deploy_via_api.py --use-contents  # 强制使用 Contents API 回退方案
"""
import argparse
import base64
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
OWNER = "Michel-Yang"
REPO = "agent-skills-catalog"
BRANCH = "main"
API = "https://api.github.com"
R = f"/repos/{OWNER}/{REPO}"

# 唯一部署清单 = 项目目录整理后的最终版产物（按用途分组）。
# 脚本会把远端仓库同步为与 FILE_MAP 完全一致（自动删除多余文件），
# 因此项目目录增删文件后，必须同步修改这里，否则下次部署会误删。
# cat/*.html 由 build_seo_assets.py 每周刷新生成，在 read_files() 中动态展开。
# 文本文件读取时换行符规范化为 LF；二进制文件（og-image.png）以 base64 直传。
FILE_MAP = [
    # 文档与仓库配置
    ("README.md", "README.md"),
    (".gitignore", ".gitignore"),
    # 页面：index.html 为 Pages 首页，内容映射自 static_data.html
    ("index.html", "static_data.html"),
    ("static_data.html", "static_data.html"),
    ("static_data_full.html", "static_data_full.html"),  # <noscript> 降级入口
    ("index_search.html", "index.html"),                  # 交互式分类检索页
    # SEO 资产（sitemap / robots / 分享图）
    ("sitemap.xml", "sitemap.xml"),
    ("robots.txt", "robots.txt"),
    ("og-image.png", "og-image.png"),
    ("og-image.svg", "og-image.svg"),
    # 数据与核验产物
    ("data.js", "data.js"),
    ("assets/skills_clean.json", "assets/skills_clean.json"),
    ("assets/skills_clean.csv", "assets/skills_clean.csv"),
    ("assets/skills_top500.json", "assets/skills_top500.json"),
    ("assets/skills_top500.csv", "assets/skills_top500.csv"),
    ("assets/github_skills.json", "assets/github_skills.json"),
    ("assets/核验报告.md", "assets/核验报告.md"),
    ("assets/verification.json", "assets/verification.json"),
    # 每周日自动刷新管线（定时任务依赖，勿删）
    ("build_dataset.py", "build_dataset.py"),
    ("refine_dataset.py", "refine_dataset.py"),
    ("clean_and_build.py", "clean_and_build.py"),
    ("build_static_page.py", "build_static_page.py"),
    ("build_seo_assets.py", "build_seo_assets.py"),
    ("catalog_template.html", "catalog_template.html"),
    ("styles.css", "styles.css"),
    ("site_config.py", "site_config.py"),                # SEO / 统计唯一配置源
    ("deploy_via_api.py", "deploy_via_api.py"),
    # 访问统计后端方案（可选，默认不启用）
    ("analytics-worker.js", "analytics-worker.js"),
    ("wrangler.toml.example", "wrangler.toml.example"),
]

BINARY_EXTS = (".png", ".jpg", ".jpeg", ".gif", ".ico", ".webp")
B64_PREFIX = "__RAW_B64__:"


def api(method, path, token, body=None):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(
        API + path, data=data, method=method,
        headers={
            "Authorization": "Bearer " + token,
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "workbuddy-local-deploy",
            "Content-Type": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8", "replace") or "{}")
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read().decode("utf-8", "replace") or "{}")
    except Exception as exc:
        return -1, {"message": f"{type(exc).__name__}: {exc}"}


def token_from_credential_manager():
    """回退读取：供每周定时任务复用本机已持久化的凭据，不打印 token。"""
    try:
        p = subprocess.run(
            ["git", "credential", "fill"],
            input="protocol=https\nhost=github.com\n\n",
            text=True, capture_output=True, timeout=20,
        )
        for line in p.stdout.splitlines():
            if line.startswith("password="):
                return line.split("=", 1)[1].strip()
    except Exception:
        pass
    return None


def read_files():
    """读取部署清单；动态展开 cat/c-XX.html；二进制文件以 base64 直传。"""
    entries = list(FILE_MAP)
    cat_dir = os.path.join(HERE, "cat")
    if os.path.isdir(cat_dir):
        for name in sorted(os.listdir(cat_dir)):
            if re.fullmatch(r"c-\d{2}\.html", name):
                entries.append((f"cat/{name}", f"cat/{name}"))

    out, missing = [], []
    for remote, local in entries:
        path = os.path.join(HERE, local)
        if not os.path.exists(path):
            missing.append(local)
            continue
        if local.lower().endswith(BINARY_EXTS):
            with open(path, "rb") as fh:
                out.append((remote, B64_PREFIX + base64.b64encode(fh.read()).decode("ascii")))
        else:
            with open(path, "r", encoding="utf-8") as fh:
                out.append((remote, fh.read()))
    out.append((".nojekyll", ""))
    return out, missing


def b64(text):
    """对文本编码；已预编码的二进制内容直接返回其 base64。"""
    if text.startswith(B64_PREFIX):
        return text[len(B64_PREFIX):]
    return base64.b64encode(text.encode("utf-8")).decode("ascii")


def remote_state(token):
    """返回 (base_commit_sha, base_tree_sha, remote_blob_paths)。仓库为空时均为 None/空集。"""
    status, ref = api("GET", f"{R}/git/ref/heads/{BRANCH}", token)
    if status != 200:
        return None, None, set()
    commit = ref["object"]["sha"]
    status, cinfo = api("GET", f"{R}/git/commits/{commit}", token)
    tree = cinfo.get("tree", {}).get("sha") if status == 200 else None
    paths = set()
    if tree:
        status, tinfo = api("GET", f"{R}/git/trees/{tree}?recursive=1", token)
        if status == 200:
            paths = {x["path"] for x in tinfo.get("tree", []) if x.get("type") == "blob"}
    return commit, tree, paths


def deploy_git_data(token, files, msg):
    """首选方案：Git Data API 单个 commit；已有 main 时基于 base_tree 增量更新并删除多余文件。"""
    base_commit, base_tree, remote_paths = remote_state(token)
    if base_commit:
        print(f"[MODE] 增量提交（基于 main {base_commit[:10]}）")
    else:
        print("[MODE] 空仓库，创建 root commit + main 分支")

    tree = []
    for idx, (path, content) in enumerate(files, 1):
        status, info = api("POST", f"{R}/git/blobs", token,
                           {"content": b64(content), "encoding": "base64"})
        if status != 201:
            print(f"  blob FAIL {path}: HTTP {status} {info.get('message','')}")
            return False
        tree.append({"path": path, "mode": "100644", "type": "blob", "sha": info["sha"]})
        if idx % 10 == 0 or idx == len(files):
            print(f"  blobs [{idx}/{len(files)}] OK")

    # 删除远端多余文件：保持线上仓库与最终版产物严格一致
    keep = {p for p, _ in files}
    extra = sorted(remote_paths - keep)
    for path in extra:
        tree.append({"path": path, "mode": "100644", "type": "blob", "sha": None})
    if extra:
        print(f"  [CLEAN] 删除远端 {len(extra)} 个旧文件：{', '.join(extra)}")

    payload = {"tree": tree}
    if base_tree:
        payload["base_tree"] = base_tree           # 保留未变更文件
    status, t = api("POST", f"{R}/git/trees", token, payload)
    if status != 201:
        print("  tree FAIL:", status, t.get("message", ""))
        return False

    cpayload = {"message": msg, "tree": t["sha"]}
    if base_commit:
        cpayload["parents"] = [base_commit]        # 保留提交历史
    status, c = api("POST", f"{R}/git/commits", token, cpayload)
    if status != 201:
        print("  commit FAIL:", status, c.get("message", ""))
        return False

    if base_commit:
        status, r = api("PATCH", f"{R}/git/refs/heads/{BRANCH}", token,
                        {"sha": c["sha"], "force": False})
        ok = status == 200
    else:
        status, r = api("POST", f"{R}/git/refs", token,
                        {"ref": f"refs/heads/{BRANCH}", "sha": c["sha"]})
        ok = status == 201
    if not ok:
        print("  ref FAIL:", status, r.get("message", ""))
        return False
    print(f"  commit {c['sha'][:10]} → refs/heads/{BRANCH} 更新成功")
    return True


def deploy_contents(token, files, msg):
    """回退方案：Contents API 逐文件写入（更新已有文件必须携带 sha）。"""
    keep = {p for p, _ in files}

    def content_path(path):
        return f"{R}/contents/{urllib.parse.quote(path, safe='/')}"

    for idx, (path, content) in enumerate(files, 1):
        status, cur = api("GET", content_path(path) + f"?ref={BRANCH}", token)
        body = {"message": msg, "content": b64(content), "branch": BRANCH}
        if status == 200 and isinstance(cur, dict) and cur.get("sha"):
            body["sha"] = cur["sha"]
        status, info = api("PUT", content_path(path), token, body)
        if status not in (200, 201):
            print(f"  [{idx}/{len(files)}] FAIL {path}: HTTP {status} {info.get('message','')}")
            return False
        if idx % 10 == 0 or idx == len(files):
            print(f"  [{idx}/{len(files)}] OK")

    # 回退方案同样清理远端多余文件
    _, _, remote_paths = remote_state(token)
    for path in sorted(remote_paths - keep):
        status, cur = api("GET", content_path(path) + f"?ref={BRANCH}", token)
        if status == 200 and isinstance(cur, dict) and cur.get("sha"):
            api("DELETE", content_path(path), token,
                {"message": f"chore: remove deprecated file {path}",
                 "sha": cur["sha"], "branch": BRANCH})
            print(f"  [CLEAN] deleted {path}")
    return True


def enable_pages(token):
    status, info = api("POST", f"{R}/pages", token,
                       {"source": {"branch": BRANCH, "path": "/"}})
    if status in (201, 204):
        print("[OK] GitHub Pages 已启用：main / root")
    elif status == 409:
        s2, _ = api("PUT", f"{R}/pages", token,
                    {"source": {"branch": BRANCH, "path": "/"}})
        print("[OK] Pages 已存在，源已更新" if s2 in (200, 204)
              else f"[WARN] Pages 更新 HTTP {s2}")
    else:
        print(f"[WARN] Pages 自动启用失败：HTTP {status} {info.get('message','')}")
        print("       请在仓库 Settings → Pages 手动选择 main / root")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--verify-only", action="store_true")
    ap.add_argument("--skip-pages", action="store_true")
    ap.add_argument("--use-contents", action="store_true", help="强制使用 Contents API 回退方案")
    args = ap.parse_args()

    token = os.environ.get("GITHUB_TOKEN", "").strip()
    source = "GITHUB_TOKEN 环境变量" if token else ""
    if not token:
        token = token_from_credential_manager()
        source = "本机 Git Credential Manager" if token else ""
    if not token:
        print("[ERROR] 未找到有效凭据：请设置 GITHUB_TOKEN，或更新本机凭据管理器中的 GitHub 凭据")
        return 1
    print("[INFO] 凭据来源：", source)
    status, info = api("GET", R, token)
    if status != 200:
        print(f"[ERROR] token 无效或仓库不可访问：HTTP {status} {info.get('message','')}")
        return 1
    print(f"[OK] token 有效 | 仓库 {info['full_name']} | push={info['permissions']['push']} | size={info['size']}")
    if args.verify_only:
        return 0

    files, missing = read_files()
    if missing:
        print("[WARN] 跳过不存在的本地文件：", ", ".join(missing))
    payload_chars = sum(len(b64(c)) for _, c in files)
    print(f"[PUSH] {len(files)} 个文件 / base64 payload {payload_chars:,} chars，经 api.github.com")
    msg = f"deploy: agent skills catalog {datetime.now():%Y-%m-%d %H:%M}"

    ok = False
    if not args.use_contents:
        print("[MODE] Git Data API（单个 commit）")
        ok = deploy_git_data(token, files, msg)
        if not ok:
            print("[FALLBACK] 切换到 Contents API 逐文件写入")
    if not ok:
        ok = deploy_contents(token, files, msg)
    if not ok:
        print("[ERROR] 部署失败")
        return 3

    status, info = api("GET", f"{R}/contents/index.html", token)
    print("[VERIFY] index.html:", "HTTP 200" if status == 200 else f"HTTP {status}")
    _, _, paths = remote_state(token)
    print(f"[VERIFY] 远端文件数：{len(paths)}（目标 {len(files)}）")

    if not args.skip_pages:
        enable_pages(token)
    status, info = api("GET", f"{R}/pages", token)
    url = info.get("html_url") or f"https://{OWNER.lower()}.github.io/{REPO}/"
    print(f"[DONE] 访问地址（构建约需 1-2 分钟）：{url}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
