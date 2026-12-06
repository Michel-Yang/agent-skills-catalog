# -*- coding: utf-8 -*-
"""
兜底部署通道：使用临时 GitHub PAT 直接 git push，并自动启用 GitHub Pages。

适用场景：WorkBuddy GitHub 连接器返回 403 Resource not accessible by integration
（App 缺少 Contents 写权限或未授权该仓库）时，绕过连接器完成部署。

用法：
    set GITHUB_TOKEN=<你的 PAT>        (Windows CMD)
    $env:GITHUB_TOKEN="<你的 PAT>"     (PowerShell)
    python deploy_via_pat.py

安全说明：
- Token 仅从环境变量读取，不写入任何文件、不打印、不出现在命令行参数中。
- 通过 git 的 http.extraheader 环境变量传递凭据，进程列表不可见。
- 推荐使用 fine-grained PAT：限定本仓库 + Contents(读写) + Pages(读写)。
  或 classic PAT 仅勾选 repo scope。用完请在 GitHub Settings 中撤销。
"""
import base64
import json
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
OWNER = "Michel-Yang"
REPO = "agent-skills-catalog"
BRANCH = "main"

# 与 deploy_to_github.py 保持一致的推送清单：(远端路径, 本地相对路径)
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
]

API = "https://api.github.com"


def run(cmd, cwd, env=None, capture=True):
    return subprocess.run(
        cmd, cwd=cwd, env=env, check=True,
        stdout=subprocess.PIPE if capture else None,
        stderr=subprocess.STDOUT if capture else None,
        text=True,
    )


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


def main():
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    if not token:
        print("[ERROR] 未设置环境变量 GITHUB_TOKEN。")
        print("        请在 GitHub → Settings → Developer settings → Personal access tokens")
        print("        生成 PAT（fine-grained：本仓库 + Contents 读写 + Pages 读写），")
        print("        然后以环境变量方式提供给本脚本。")
        return 1

    status, info = api("GET", f"/repos/{OWNER}/{REPO}", token)
    if status != 200:
        print(f"[ERROR] 无法访问仓库：HTTP {status} {info.get('message','')}")
        return 1
    print(f"[OK] 仓库可访问：{info['full_name']} | 默认分支 {info.get('default_branch')} | push={info['permissions']['push']}")

    work = tempfile.mkdtemp(prefix="skills-deploy-")
    try:
        missing = []
        for remote, local in FILE_MAP:
            src = os.path.join(HERE, local)
            if not os.path.exists(src):
                missing.append(local)
                continue
            dst = os.path.join(work, remote)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copyfile(src, dst)
        with open(os.path.join(work, ".nojekyll"), "w", encoding="utf-8") as fh:
            fh.write("")
        if missing:
            print("[WARN] 跳过不存在的本地文件：", ", ".join(missing))
        print(f"[PUSH] 暂存 {len(FILE_MAP) - len(missing) + 1} 个文件到临时目录 {work}")

        run(["git", "init", "-b", BRANCH], work)
        run(["git", "config", "user.email", "workbuddy@local"], work)
        run(["git", "config", "user.name", "WorkBuddy Deploy"], work)
        run(["git", "add", "-A"], work)
        run(["git", "commit", "-m", "deploy: agent skills catalog (initial)"], work)

        b64 = base64.b64encode(("x-access-token:" + token).encode()).decode()
        env = os.environ.copy()
        env["GIT_CONFIG_COUNT"] = "1"
        env["GIT_CONFIG_KEY_0"] = "http.https://github.com/.extraheader"
        env["GIT_CONFIG_VALUE_0"] = "AUTHORIZATION: basic " + b64

        remote_url = f"https://github.com/{OWNER}/{REPO}.git"
        try:
            out = run(["git", "push", "-u", remote_url, f"{BRANCH}:{BRANCH}"], work, env)
            print("[OK] 推送完成：", (out.stdout or "").strip()[-200:])
        except subprocess.CalledProcessError as exc:
            print("[ERROR] git push 失败：", (exc.stdout or "")[-500:])
            return 3
    finally:
        shutil.rmtree(work, ignore_errors=True)

    # 启用 GitHub Pages
    status, info = api("POST", f"/repos/{OWNER}/{REPO}/pages", token,
                       {"source": {"branch": BRANCH, "path": "/"}})
    if status in (201, 204):
        print("[OK] GitHub Pages 已启用")
    elif status == 409:
        status2, _ = api("PUT", f"/repos/{OWNER}/{REPO}/pages", token,
                         {"source": {"branch": BRANCH, "path": "/"}})
        print("[OK] GitHub Pages 已存在，源配置已更新" if status2 in (200, 204)
              else f"[WARN] Pages 更新返回 HTTP {status2}")
    else:
        print(f"[WARN] Pages 自动启用失败：HTTP {status} {info.get('message','')}")
        print("       请在仓库 Settings → Pages 手动选择 main / root。")

    status, info = api("GET", f"/repos/{OWNER}/{REPO}/pages", token)
    url = info.get("html_url") or f"https://{OWNER.lower()}.github.io/{REPO}/"
    print(f"[DONE] 访问地址（Pages 构建约需 1-2 分钟）：{url}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
