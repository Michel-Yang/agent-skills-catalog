# GitHub 热门 Agent Skills 清单

按类目下拉筛选的静态数据页，收录 **336 条**经去噪的 Agent Skills 相关 GitHub 仓库。所有 Star / Fork / 更新时间均来自 GitHub Search API 实时返回，非人工填写。

## 在线访问

GitHub Pages 已启用（`main` / `root`），每次推送自动构建发布，无需手动设置：

```
https://michel-yang.github.io/agent-skills-catalog/
```

仓库地址：`https://github.com/Michel-Yang/agent-skills-catalog`

## 页面入口

| 文件 | 说明 |
|---|---|
| `index.html` | **主页**（内容映射自 `static_data.html`）：下拉类目筛选版，默认展示「精选合集」 |
| `static_data.html` | 同上，单文件、零外部请求，可离线双击打开 |
| `index_search.html` | 交互式分类检索工具（关键词、人群、排序、分页） |
| `static_data_full.html` | 全量静态数据卷（零 JavaScript），禁用 JS 时的降级入口，也适合打印为 PDF |
| `cat/c-01.html` … `cat/c-17.html` | 17 个独立类目落地页，各有独立标题、描述、canonical 与结构化数据 |

> 部署映射：`index.html` ← 本地 `static_data.html`；`index_search.html` ← 本地 `index.html`。映射关系以 `deploy_via_api.py` 的 `FILE_MAP` 为唯一事实来源。

---

## SEO 改进

### 1. 语义化结构

- 顶层 `header[role=banner]` / `main#main-content` / `footer[role=contentinfo]`，新增 skip link「跳到主要内容」。
- 标题层级严格递进：`h1`（站点）→ `h2`（区块）→ `h3`（类目）→ `h4`（仓库名，原为裸 `<a>`）。
- 新增 `<nav>`：类目导航、面包屑（类目页）、页脚站点信息；`aria-label` / `aria-labelledby` / `aria-current` / `aria-controls` 关联。
- 336 张卡片均为 `<article>` 并带 `aria-label`；结果计数使用 `role="status" aria-live="polite"`。

### 2. 页面元数据

`title` / `description` / `keywords` 均按当前数据动态生成（含条数、类目数、检索年份），另有 `author`、`robots`（`index,follow,max-snippet:-1,max-image-preview:large`）、`theme-color`、`color-scheme`、`format-detection`、`viewport`（含 `viewport-fit=cover`）。`canonical` 统一指向规范根地址，消解 `index.html` 与 `static_data.html` 的重复内容；两个附属页面各自使用自引用 canonical。

### 3. 社交分享元数据

Open Graph（`og:type/site_name/locale/title/description/url/image/image:type/width/height/alt`）与 Twitter Card（`summary_large_image`）齐全。分享图 `og-image.png`（1200×630）由 `build_seo_assets.py` 用 **Python 标准库**生成（自绘点阵字体 + PNG 编码），无任何第三方依赖、可随每周刷新复现；另附矢量版 `og-image.svg`。

### 4. 图片与图形替代文本

- 站点标记为内联 SVG data URI 的 `<img alt="…">`，零外部请求、离线可用。
- 所有 CSS 刻度条补 `role="img" aria-label="…"`（如「Star 相对刻度约 72%」）；纯装饰方块标 `aria-hidden="true"`。
- 分享图提供 `og:image:alt` 与 `twitter:image:alt`。
- 类目页使用内联 `<svg role="img" aria-label="…">`。

### 5. 站点地图与爬虫规则

- `sitemap.xml`：首页（priority 1.0）、`index_search.html`（0.6）、`static_data_full.html`（0.4）与 17 个类目页（0.7），含 `lastmod` / `changefreq`，随数据刷新自动重建。
- `robots.txt`：`Allow: /`，屏蔽本地才有的缓存/快照目录，并显式声明 `Sitemap` 绝对地址。
- 类目页各自拥有独立且不同的条目内容与 `ItemList` 结构化数据，避免 17 个雷同 doorway 页；首页 `?cat=<类目>` 参数用于分享直达，不写入 sitemap（其 canonical 归集到首页）。
- JSON-LD：`WebSite` + `CollectionPage`/`ItemList`（只列初始可见条目，与页面内容严格对应）+ `Dataset`（含 CSV / JSON 数据下载分发）；类目页另含 `BreadcrumbList`。

### 6. 移动端与首屏

- 移动端下拉框 `font-size:16px`（防 iOS 自动缩放）、触摸目标 ≥44px、`safe-area-inset`、长文本 `overflow-wrap:anywhere`、`prefers-reduced-motion` 降级。
- 首屏：HTML 去掉行首缩进空白、CSS 去注释压缩；`.cat` / `.entry` 使用 `content-visibility:auto` + `contain-intrinsic-size`，使「全部类目」展开时离屏卡片跳过渲染；保持默认只显示 1 个类目（49 条）而非 336 条。
- 系统字体栈、无 CDN / 无 `@import` / 无外部图片；脚本置于 `</body>` 前且仅一段。

---

## 访问统计与隐私合规

### 技术边界（必读）

**纯静态前端无法独立完成 PV / UV / IP 统计**：前端只能看到「自己这一次」访问，无法跨访客汇总；客户端公网 IP 既不能由 JS 可靠获取，也没有地方持久化。要得到总访问量、独立访客与访问 IP，必须有服务端在收到请求时记录，或接入第三方统计服务。

因此本项目采用**可选后端**设计：

| 状态 | 页面行为 |
|---|---|
| 默认（`ANALYTICS_ENDPOINT` 为空） | **不注入任何网络代码**，页面保持单文件 / 零外部请求 / 可离线；统计卡片显示「未启用 · 零外部请求」，数值为 `—`，**不伪造数据** |
| 配置端点后 | 注入 `navigator.sendBeacon` 埋点（降级 `fetch keepalive`）与 `GET /stats` 拉取，页面展示真实 PV / UV / 最近脱敏 IP 网段 |

### 自建后端：`analytics-worker.js`（Cloudflare Worker + KV）

| 指标 | 实现方式 |
|---|---|
| 总访问量 PV | `pv:total` 聚合计数（不含个人信息，长期保留） |
| 独立访客 UV | `SHA-256(密钥 + IP)` 假名化去重键，90 天滚动窗口；另按日 UV 使用每日轮换盐，跨日不可关联 |
| 访问 IP 地址 | **仅记录脱敏网段**：IPv4 保留 `/24`（如 `203.0.113.0/24`）、IPv6 保留 `/48`，附国家与时间戳；**原始 IP 从不落盘** |
| 明细查看 | `GET /stats/detail` 需 `ADMIN_TOKEN`；`DELETE /stats` 支持清空（响应删除权） |

端点：`POST /track`、`GET /stats`、`GET /stats/detail`、`DELETE /stats`、`OPTIONS` 预检。Worker 与前端用 `text/plain` 负载避免 CORS 预检；`ALLOWED_ORIGIN` 限制来源。已知限制：Workers KV 最终一致，极高并发下计数可能少量少计，精确场景建议改 Durable Objects（接口不变）。

**启用步骤**

```bash
npm i -g wrangler && wrangler login
cp wrangler.toml.example wrangler.toml
wrangler kv namespace create STATS        # 把 id 填入 wrangler.toml
wrangler secret put ANALYTICS_SALT        # 随机长字符串，用于 IP 哈希，务必保密
wrangler secret put ADMIN_TOKEN           # 管理令牌
wrangler deploy
```

随后把 Worker URL 填入 `site_config.py` 的 `ANALYTICS_ENDPOINT`（或设置同名环境变量），重跑：

```bash
python build_static_page.py
python build_seo_assets.py
python deploy_via_api.py
```

> `ANALYTICS_SALT` / `ADMIN_TOKEN` 只能通过 `wrangler secret` 注入，不要写入仓库、配置文件或对话。部署脚本也不会把 token 写入任何文件。

### 第三方替代方案对比

| 方案 | PV | UV | IP | Cookie | 备注 |
|---|:---:|:---:|:---:|:---:|---|
| 自建 Worker（本方案） | ✅ | ✅ | ✅ 脱敏 | ❌ | 唯一能满足「IP」需求且自主可控；需自行部署与合规 |
| Cloudflare Web Analytics | ✅ | ✅ | ❌ | ❌ | 免费、无 Cookie、隐私友好，但不暴露 IP |
| Umami（自托管） | ✅ | ✅ | ❌ | ❌ | 可看来源/页面，默认不存 IP；需自有服务器 |
| 不蒜子 busuanzi | ✅ | ✅ | ❌ | ❌ | 接入最简单，仅 PV/UV，依赖第三方请求 |
| GA4 / 百度统计 | ✅ | ✅ | ❌ | ✅ | 不开放 IP；需 Cookie 同意横幅，且涉及跨境数据传输合规 |

### 隐私合规清单

IP 在《个人信息保护法》（PIPL）下属个人信息，GDPR 下属个人数据。本项目落地的措施：

1. **告知**：页面「站点访问统计」区块与页脚均说明采集范围、目的与保留期限。
2. **最小必要**：只记录页面路径与类目参数；忽略 referrer、标题、User-Agent；不使用 Cookie、不生成设备指纹、不做跨站追踪。
3. **去标识化**：原始 IP 立即转为脱敏网段与带密钥哈希，密钥由 `wrangler secret` 注入，不出现在代码、日志或响应中。
4. **目的限定**：仅用于站点访问量统计，不用于广告、画像或与第三方共享。
5. **存储期限**：含个人信息的键统一 90 天 TTL 自动删除；仅保留不可逆的聚合计数。
6. **用户权利**：服务端与前端双重尊重 `DNT`；页面提供「退出统计」开关（localStorage）；`DELETE /stats` 可清空数据。
7. **公开接口最小化**：`/stats` 只返回聚合值与最近一个脱敏网段，明细需管理令牌。

> 若站点面向欧盟用户，仍建议补充隐私政策页面与合法性基础说明（合法利益评估）；自建 Worker 可通过 `[placement]` 指定区域以减少跨境传输。

---

## 目录结构

项目文件统一 LF 换行。推送范围由 `deploy_via_api.py` 的 `FILE_MAP` **唯一决定**：固定映射 + `cat/c-XX.html` 动态展开 + `.nojekyll`。脚本会自动删除远端多余文件，增删文件必须同步修改 `FILE_MAP`（类目页由生成器按编号展开，无需手工登记）。

| 分组 | 文件 | 用途 |
|---|---|---|
| 页面 | `static_data.html`、`index.html`、`static_data_full.html`、`cat/*.html` | 最终页 / 交互检索页 / 降级页 / 17 个类目页 |
| SEO 资产 | `sitemap.xml`、`robots.txt`、`og-image.png`、`og-image.svg` | 站点地图、爬虫规则、分享图 |
| 页面依赖 | `catalog_template.html`、`styles.css` | 原压缩包视觉体系，供生成器内联 |
| 配置 | `site_config.py` | **SEO / 统计唯一配置源**（canonical、OG、统计端点、保留期） |
| 数据 | `data.js`、`assets/skills_clean.json/.csv` | 最终 336 条清单 |
| 中间数据 | `assets/skills_top500.json/.csv`、`assets/github_skills.json`、`assets/verification.json` | Top 500 候选池、原清单白名单、逐条核验结果 |
| 报告 | `assets/核验报告.md` | 口径、分布、Top 20 与原清单星数对照 |
| 管线 | `build_dataset.py` → `refine_dataset.py` → `clean_and_build.py` → `build_static_page.py` → `build_seo_assets.py` → `deploy_via_api.py` | 抓取 → 分类 → 去噪 → 页面 → SEO 资产 → 部署 |
| 统计后端（可选） | `analytics-worker.js`、`wrangler.toml.example` | Cloudflare Worker + KV，默认不启用 |
| 文档 | `README.md`、`.gitignore` | — |

**不推送（仅本地保留）**：`assets/_cache/`（GitHub API 响应缓存，约 10.9 MB）、`assets/snapshots/` 与 `assets/refresh_log.md`（每周刷新留痕）、`__pycache__/`、`wrangler.toml`（含密钥，勿提交）。

## 数据口径

- **检索式**：6 个 skills 类 topic + 2 个 `in:name,description` 精确短语，共 8 组，按 `stargazers_count` 降序，自适应分页合并去重。
- **去噪规则**：`保留 = 名称/描述明确含 skill OR 属于原压缩包清单白名单`。剔除仅靠 topic 蹭标签的高星无关项目（如 `langgenius/dify`、`Snailclimb/JavaGuide`、`morluto/rea`）。
- **白名单**：原始压缩包中的 20 条精选条目 100% 保留，不受 Star 阈值影响。
- **分类**：基于 topics 与描述自动归类为 17 类，边界仓库可能存在误判，非 GitHub 官方分类。

> GitHub 不存在官方「Agent Skills 榜单」，本清单是**相关仓库榜**，不是技能数量榜。

## 自动刷新

每周日 09:00 自动重跑数据管线并推送到本仓库，管线末端追加 `build_seo_assets.py` 以同步重建 sitemap、分享图与 17 个类目页。质量约束：API 实时值、剔除 topic 噪声、20 条白名单全保留；API 失败／限流、候选池 < 500 或条目数波动 > 40% 时中止并回滚，日志写入 `assets/refresh_log.md`。凭据从本机 Git Credential Manager 持久化读取（或环境变量 `GITHUB_TOKEN`）。

## 本地重建与验证

```bash
python build_dataset.py          # GitHub API 抓取
python refine_dataset.py         # 相关性标记与分类
python clean_and_build.py        # 去噪，生成数据 / data.js / index.html
python build_static_page.py      # 生成 static_data.html（SEO 主页面）
python build_seo_assets.py       # 生成 sitemap.xml / robots.txt / og-image.* / cat/*.html
python deploy_via_api.py         # 同步远端并确保 Pages 源为 main/root
```

常用校验：

```bash
python deploy_via_api.py --verify-only                 # 校验凭据与仓库状态
python -B -c "import ast;[ast.parse(open(f,encoding='utf-8').read()) for f in ['site_config.py','build_static_page.py','build_seo_assets.py','deploy_via_api.py']];print('syntax OK')"
node --check <(python -B -c "import re;print(re.search(r'<script>(.*?)</script>',open('static_data.html',encoding='utf-8').read(),re.S).group(1))")  # 内联脚本语法
python -B -c "import xml.dom.minidom as m;m.parse('sitemap.xml');print('sitemap XML OK')"
```

生成脚本均显式以 LF 写文件，部署读取时亦规范化为 LF，因此本地与远端字节一致。

## 免责

「检索新增」条目的安装命令 `npx skills add <仓库>` 为通用参考，请以各仓库 README 为准；原清单 20 条沿用原始已确认命令。本页为静态快照，不会自动刷新。访问统计为可选能力，默认关闭；启用前请按上节完成隐私告知与合规评估。
