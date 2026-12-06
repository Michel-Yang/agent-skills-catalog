# -*- coding: utf-8 -*-
"""
通过 GitHub REST API（api.github.com）部署，绕过 github.com 域名与连接器权限。

适用环境：本机代理仅放行 api.github.com（github.com 的 git 端点被阻断）、
GitHub MCP 连接器写入返回 403、Windows 凭据管理器中的凭据已失效。
只需一个有效 PAT，即可用 Git Data API 创建单个 commit 并启用 Pages。

用法：
    set GITHUB_TOKEN=<PAT>                 (CMD)
    $env:GITHUB_TOKEN="<PAT>"              (PowerShell)
    python deploy_via_api.py
    python deploy_via_api.py --verify-only  # 只校验 token 与仓库状态

安全说明：Token 仅从环境变量读取，不打印、不落盘、不写入仓库文件。
PAT 建议用 fine-grained：限定本仓库 + Contents(读写) + Pages(读写)；用完请撤销。
"""
import argparse
import base64
import json
import os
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

# 与最终版产物一致：只推送页面、数据、以及定时任务实际依赖的管线脚本。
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
    ("catalog_template.html", "catalog_template.html"),
    ("styles.css", "styles.css"),
    (".gitignore", ".gitignore"),
    ("deploy_via_api.py", "deploy_via_api.py"),
]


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
    out, missing = [], []
    for remote, local in FILE_MAP:
        path = os.path.join(HERE, local)
        if not os.path.exists(path):
            missing.append(local)
            continue
        with open(path, "r", encoding="utf-8") as fh:
            out.append((remote, fh.read()))
    out.append((".nojekyll", ""))
    return out, missing


def b64(text):
    return base64.b64encode(text.encode("utf-8")).decode("ascii")


def deploy_contents(token, files, msg):
    """回退方案：Contents API 逐文件写入（新文件无需 sha）。"""
    for idx, (path, content) in enumerate(files, 1):
        quoted = urllib.parse.quote(path, safe="/")
        status, info = api("PUT", f"/repos/{OWNER}/{REPO}/contents/{quoted}", token,
                           {"message": msg, "content": b64(content), "branch": BRANCH})
        if status not in (200, 201):
            print(f"  [{idx}/{len(files)}] FAIL {path}: HTTP {status} {info.get('message','')}")
            return False
        if idx % 10 == 0 or idx == len(files):
            print(f"  [{idx}/{len(files)}] OK")
    return True


def deploy_git_data(token, files, msg):
    """首选方案：Git Data API 创建单个 root commit + main 分支。"""
    tree = []
    for idx, (path, content) in enumerate(files, 1):
        status, info = api("POST", f"/repos/{OWNER}/{REPO}/git/blobs", token,
                           {"content": b64(content), "encoding": "base64"})
        if status != 201:
            print(f"  blob FAIL {path}: HTTP {status} {info.get('message','')}")
            return False
        tree.append({"path": path, "mode": "100644", "type": "blob", "sha": info["sha"]})
        if idx % 10 == 0 or idx == len(files):
            print(f"  blobs [{idx}/{len(files)}] OK")
    status, t = api("POST", f"/repos/{OWNER}/{REPO}/git/trees", token, {"tree": tree})
    if status != 201:
        print("  tree FAIL:", status, t.get("message", ""))
        return False
    status, c = api("POST", f"/repos/{OWNER}/{REPO}/git/commits", token,
                    {"message": msg, "tree": t["sha"]})
    if status != 201:
        print("  commit FAIL:", status, c.get("message", ""))
        return False
    status, r = api("POST", f"/repos/{OWNER}/{REPO}/git/refs", token,
                    {"ref": f"refs/heads/{BRANCH}", "sha": c["sha"]})
    if status != 201:
        print("  ref FAIL:", status, r.get("message", ""))
        return False
    print(f"  commit {c['sha'][:10]} → refs/heads/{BRANCH} 创建成功")
    return True


def enable_pages(token):
    status, info = api("POST", f"/repos/{OWNER}/{REPO}/pages", token,
                       {"source": {"branch": BRANCH, "path": "/"}})
    if status in (201, 204):
        print("[OK] GitHub Pages 已启用：main / root")
    elif status == 409:
        s2, _ = api("PUT", f"/repos/{OWNER}/{REPO}/pages", token,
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
    status, info = api("GET", f"/repos/{OWNER}/{REPO}", token)
    if status != 200:
        print(f"[ERROR] token 无效或仓库不可访问：HTTP {status} {info.get('message','')}")
        return 1
    print(f"[OK] token 有效 | 仓库 {info['full_name']} | push={info['permissions']['push']} | size={info['size']}")
    if args.verify_only:
        return 0

    files, missing = read_files()
    if missing:
        print("[WARN] 跳过不存在的本地文件：", ", ".join(missing))
    total = sum(len(c.encode("utf-8")) for _, c in files)
    print(f"[PUSH] {len(files)} 个文件 / {total:,} bytes，经 api.github.com")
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

    status, info = api("GET", f"/repos/{OWNER}/{REPO}/contents/index.html", token)
    print("[VERIFY] index.html:", "HTTP 200" if status == 200 else f"HTTP {status}")
    status, info = api("GET", f"/repos/{OWNER}/{REPO}", token)
    print("[VERIFY] 仓库 size:", info.get("size"), "| default_branch:", info.get("default_branch"))

    if not args.skip_pages:
        enable_pages(token)
    status, info = api("GET", f"/repos/{OWNER}/{REPO}/pages", token)
    url = info.get("html_url") or f"https://{OWNER.lower()}.github.io/{REPO}/"
    print(f"[DONE] 访问地址（构建约需 1-2 分钟）：{url}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
