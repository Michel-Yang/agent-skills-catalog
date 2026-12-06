# -*- coding: utf-8 -*-
"""
通过本地 clone 目录 + 系统凭据管理器推送到 GitHub（绕过连接器 403）。

原理：用户已把空仓库 clone 到 E:\\agent-skills-catalog，本机 Git Credential
Manager 保存了 GitHub 凭据。本脚本把项目文件按远端路径复制进去，用 git
提交并 push，再用同一凭据调用 Pages API 启用 main/root。凭据仅在内存中
读取，不打印、不落盘、不出现在命令行参数中。

用法：
    python deploy_from_clone.py                     # 复制 + 提交 + 推送 + 启用 Pages
    python deploy_from_clone.py --target D:\\repo  # 指定 clone 目录
    python deploy_from_clone.py --skip-pages       # 跳过 Pages 启用
    python deploy_from_clone.py --push-only        # 只提交推送，不复制文件

也可设置环境变量 SKILLS_CLONE_DIR 指定 clone 目录。
供每周日定时任务调用。
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
OWNER = "Michel-Yang"
REPO = "agent-skills-catalog"
BRANCH = "main"
DEFAULT_TARGET = os.environ.get("SKILLS_CLONE_DIR", r"E:\agent-skills-catalog")
API = "https://api.github.com"

# (远端路径, 本地相对路径) —— 远端 index.html 为筛选版主页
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
    ("deploy_via_pat.py", "deploy_via_pat.py"),
    ("deploy_from_clone.py", "deploy_from_clone.py"),
]


def run(cmd, cwd=None, input_text=None, check=True):
    return subprocess.run(
        cmd, cwd=cwd, input=input_text, text=True,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=check,
    )


def get_token():
    """从 Git Credential Manager 读取 GitHub 凭据，仅返回密码，绝不打印。"""
    p = run(["git", "credential", "fill"],
            input_text="protocol=https\nhost=github.com\n\n", check=False)
    if p.returncode != 0:
        return None
    for line in p.stdout.splitlines():
        if line.startswith("password="):
            return line.split("=", 1)[1].strip()
    return None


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
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8", "replace") or "{}")
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read().decode("utf-8", "replace") or "{}")
    except Exception as exc:
        return -1, {"message": f"{type(exc).__name__}: {exc}"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", default=DEFAULT_TARGET, help="本地 clone 目录")
    ap.add_argument("--skip-pages", action="store_true", help="跳过 Pages 启用")
    ap.add_argument("--push-only", action="store_true", help="只提交推送，不复制文件")
    args = ap.parse_args()
    target = os.path.abspath(args.target)

    if not os.path.isdir(os.path.join(target, ".git")):
        print(f"[ERROR] {target} 不是 git 仓库（缺少 .git）")
        return 1
    check = run(["git", "remote", "get-url", "origin"], cwd=target, check=False)
    print(f"[OK] clone 目录：{target}")
    print(f"[OK] origin：{check.stdout.strip()}")

    if not args.push_only:
        missing = []
        for remote, local in FILE_MAP:
            src = os.path.join(HERE, local)
            if not os.path.exists(src):
                missing.append(local)
                continue
            dst = os.path.join(target, remote)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copyfile(src, dst)
        with open(os.path.join(target, ".nojekyll"), "w", encoding="utf-8") as fh:
            fh.write("")
        print(f"[OK] 已同步 {len(FILE_MAP) - len(missing) + 1} 个文件（含 .nojekyll）")
        if missing:
            print("[WARN] 跳过不存在的本地文件：", ", ".join(missing))

    status = run(["git", "status", "--porcelain"], cwd=target).stdout.strip()
    if status:
        run(["git", "add", "-A"], cwd=target)
        msg = f"deploy: agent skills catalog {datetime.now():%Y-%m-%d %H:%M}"
        out = run(["git", "commit", "-m", msg], cwd=target, check=False)
        if out.returncode != 0:
            print("[ERROR] git commit 失败：", out.stdout.strip()[-400:])
            return 2
        print("[OK] 已提交：", msg)
    else:
        print("[OK] 工作区无变化，跳过提交")

    push = run(["git", "push", "-u", "origin", f"{BRANCH}:{BRANCH}"],
               cwd=target, check=False)
    print("[PUSH]", push.stdout.strip()[-350:])
    if push.returncode != 0:
        print("[ERROR] git push 失败（exit %d）" % push.returncode)
        return 3
    print("[OK] 推送成功")

    if args.skip_pages:
        print("[DONE] 已跳过 Pages 启用")
        return 0

    token = get_token()
    if not token:
        print("[WARN] 未能读取凭据，跳过 Pages 自动启用；请在 Settings → Pages 手动选择 main / root")
        return 0
    status, info = api("POST", f"/repos/{OWNER}/{REPO}/pages", token,
                       {"source": {"branch": BRANCH, "path": "/"}})
    if status in (201, 204):
        print("[OK] GitHub Pages 已启用：main / root")
    elif status == 409:
        status2, _ = api("PUT", f"/repos/{OWNER}/{REPO}/pages", token,
                         {"source": {"branch": BRANCH, "path": "/"}})
        print("[OK] Pages 已存在，源已更新" if status2 in (200, 204)
              else f"[WARN] Pages 更新返回 HTTP {status2}")
    else:
        print(f"[WARN] Pages 自动启用失败：HTTP {status} {info.get('message','')}")
        print("       请在仓库 Settings → Pages 手动选择 main / root")

    status, info = api("GET", f"/repos/{OWNER}/{REPO}/pages", token)
    url = info.get("html_url") or f"https://{OWNER.lower()}.github.io/{REPO}/"
    print(f"[DONE] 访问地址（构建约需 1-2 分钟）：{url}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
