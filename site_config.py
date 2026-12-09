# -*- coding: utf-8 -*-
"""
站点级共享配置（SEO 与访问统计的唯一配置源）。

被 build_static_page.py / build_seo_assets.py / deploy_via_api.py 共同引用，
避免 canonical、sitemap、OG 绝对地址出现多处不一致。

统计默认关闭：ANALYTICS_ENDPOINT 为空时，页面不注入任何网络代码，
继续保持「单文件 / 零外部请求 / 可离线双击」的既有约束。
启用方式见 README.md 与 analytics-worker.js。
"""
import os

# ---- 站点标识 ----
SITE_URL = "https://michel-yang.github.io/agent-skills-catalog/"  # 规范根地址，结尾必须有 /
SITE_NAME = "GitHub 热门 Agent Skills 清单"
SITE_AUTHOR = "Michel-Yang"
SITE_LOCALE = "zh_CN"
REPO_URL = "https://github.com/Michel-Yang/agent-skills-catalog"

# 社交分享图：由 build_seo_assets.py 生成的本地文件，零外部请求
OG_IMAGE = "og-image.png"
OG_IMAGE_TYPE = "image/png"
OG_IMAGE_W, OG_IMAGE_H = 1200, 630
OG_IMAGE_ALT = "GitHub 热门 Agent Skills 清单封面：荧光绿档案卡风格的静态数据卷标识"

# 默认类目（数据刷新后消失时自动回退到最大类目）
DEFAULT_CAT = "精选合集"

# ---- 访问统计 ----
# 留空 = 不注入埋点。可填入 Cloudflare Worker 的公开 URL（不带结尾斜杠），
# 或在重建时通过环境变量 ANALYTICS_ENDPOINT 注入。
ANALYTICS_ENDPOINT = os.environ.get("ANALYTICS_ENDPOINT", "").strip()
ANALYTICS_RETENTION_DAYS = 90
ANALYTICS_PRIVACY_NOTE = (
    "本页统计仅记录页面路径与脱敏后的 IP 网段；原始 IP 不落盘，不使用 Cookie、"
    "不记录 UA、不用于广告或用户画像。数据保留 90 天后自动删除，"
    "并尊重浏览器 Do Not Track 与页面内的「退出统计」开关。"
)
