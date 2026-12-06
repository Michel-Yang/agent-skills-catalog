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
| `index.html` | **主页**（与 `static_data.html` 内容一致）：下拉类目筛选版，默认展示「精选合集」 |
| `static_data.html` | 同上，单文件、零外部请求，可离线双击打开 |
| `index_search.html` | 交互式分类检索工具（关键词、人群、排序、分页） |
| `static_data_full.html` | 全量静态数据卷（零 JavaScript），浏览器禁用 JS 时的降级入口 |

> 仓库内 `index.html` 由部署脚本映射自本地 `static_data.html`；`index_search.html` 映射自本地 `index.html`。

## 目录结构（整理后）

项目目录共 **20 个文件**，全部统一为 LF 换行。推送范围由 `deploy_via_api.py` 的 `FILE_MAP` **唯一决定**（21 个映射 + `.nojekyll` = 22 个远端文件）；脚本会自动删除远端多余文件，保持线上仓库与清单严格一致。

| 分组 | 文件 | 用途 |
|---|---|---|
| 页面 | `static_data.html`、`index.html`、`static_data_full.html` | 最终页 / 交互检索页 / 降级页 |
| 页面依赖 | `catalog_template.html`、`styles.css` | 原压缩包视觉体系，供生成器内联 |
| 数据 | `data.js`、`assets/skills_clean.json/.csv` | 最终 336 条清单 |
| 中间数据 | `assets/skills_top500.json/.csv`、`assets/github_skills.json`、`assets/verification.json` | Top 500 候选池、原清单白名单、逐条核验结果 |
| 报告 | `assets/核验报告.md` | 口径、分布、Top 20 与原清单星数对照 |
| 管线 | `build_dataset.py` → `refine_dataset.py` → `clean_and_build.py` → `build_static_page.py` → `deploy_via_api.py` | 抓取 → 分类 → 去噪 → 生成页面 → 部署 |
| 文档/配置 | `README.md`、`.gitignore` | — |

**不推送（仅本地保留）**：`assets/_cache/`（GitHub API 响应缓存，约 10.9 MB）、`assets/snapshots/` 与 `assets/refresh_log.md`（每周刷新留痕）、`__pycache__/`。

## 数据口径

- **检索式**：6 个 skills 类 topic + 2 个 `in:name,description` 精确短语，共 8 组，按 `stargazers_count` 降序，自适应分页合并去重。
- **去噪规则**：`保留 = 名称/描述明确含 skill OR 属于原压缩包清单白名单`。剔除仅靠 topic 蹭标签的高星无关项目（如 `langgenius/dify`、`Snailclimb/JavaGuide`、`morluto/rea`）。
- **白名单**：原始压缩包中的 20 条精选条目 100% 保留，不受 Star 阈值影响。
- **分类**：基于 topics 与描述自动归类为 17 类，边界仓库可能存在误判，非 GitHub 官方分类。

> GitHub 不存在官方「Agent Skills 榜单」，本清单是**相关仓库榜**，不是技能数量榜。

## 自动刷新

每周日 09:00 自动重跑数据管线并推送到本仓库。质量约束：API 实时值、剔除 topic 噪声、20 条白名单全保留；API 失败／限流、候选池 < 500 或条目数波动 > 40% 时中止并回滚，日志写入 `assets/refresh_log.md`。凭据从本机 Git Credential Manager 持久化读取（或环境变量 `GITHUB_TOKEN`）。

## 本地重建

```bash
python build_dataset.py       # GitHub API 抓取（响应缓存于 assets/_cache）
python refine_dataset.py      # 相关性标记与分类修订
python clean_and_build.py     # 去噪，生成 assets/skills_clean.json / CSV / data.js / index.html
python build_static_page.py   # 生成 static_data.html（最终版页面）
python deploy_via_api.py      # 同步远端仓库（含删除多余文件）并确保 Pages 源为 main/root
```

生成脚本均显式以 LF 写文件，部署读取时亦规范化为 LF，因此本地与远端字节一致。`python deploy_via_api.py --verify-only` 可单独校验凭据。

## 免责

「检索新增」条目的安装命令 `npx skills add <仓库>` 为通用参考，请以各仓库 README 为准；原清单 20 条沿用原始已确认命令。本页为静态快照，不会自动刷新。
