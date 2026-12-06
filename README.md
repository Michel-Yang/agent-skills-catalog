# GitHub 热门 Agent Skills 清单

按类目下拉筛选的静态数据页，收录 **336 条**经去噪的 Agent Skills 相关 GitHub 仓库。所有 Star / Fork / 更新时间均来自 GitHub Search API 实时返回，非人工填写。

## 在线访问

在仓库 **Settings → Pages** 中选择 `Deploy from a branch` → `main` / `root`，保存后访问：

```
https://michel-yang.github.io/agent-skills-catalog/
```

## 页面入口

| 文件 | 说明 |
|---|---|
| `index.html` | **主页**（与 `static_data.html` 内容一致）：下拉类目筛选版，默认展示「精选合集」 |
| `static_data.html` | 同上，单文件、零外部请求，可离线双击打开 |
| `index_search.html` | 交互式分类检索工具（关键词、人群、排序、分页） |
| `static_data_full.html` | 全量静态数据卷备份（零 JavaScript） |
| `top500_archive.html` | 早期 Top 500 榜单归档 |

> 仓库内 `index.html` 由部署脚本映射自本地 `static_data.html`，两者内容一致；`index_search.html` 映射自本地 `index.html`（交互检索工具）。

## 数据口径

- **检索式**：6 个 skills 类 topic + 2 个 `in:name,description` 精确短语，共 8 组，按 `stargazers_count` 降序，自适应分页合并去重。
- **去噪规则**：`保留 = 名称/描述明确含 skill OR 属于原压缩包清单白名单`。剔除仅靠 topic 蹭标签的高星无关项目（如 `langgenius/dify`、`Snailclimb/JavaGuide`、`morluto/rea`）。
- **白名单**：原始压缩包中的 20 条精选条目 100% 保留，不受 Star 阈值影响。
- **分类**：基于 topics 与描述自动归类为 17 类，边界仓库可能存在误判，非 GitHub 官方分类。

> GitHub 不存在官方「Agent Skills 榜单」，本清单是**相关仓库榜**，不是技能数量榜。

## 自动刷新

每周日 09:00 自动重跑数据管线，质量约束包括：API 实时值、剔除 topic 噪声、20 条白名单全保留；API 失败／限流、候选池 < 500 或条目数波动 > 40% 时中止并回滚，日志写入 `assets/refresh_log.md`。

## 本地重建

```bash
python build_dataset.py       # GitHub API 抓取（响应缓存于 assets/_cache）
python refine_dataset.py      # 相关性标记与分类修订
python clean_and_build.py     # 去噪，生成 assets/skills_clean.json / CSV / data.js
python build_static_page.py   # 生成 static_data.html（最终版页面）
python deploy_via_api.py      # 推送到本仓库（经 api.github.com，需 GITHUB_TOKEN 或本机凭据）
```

数据文件：`assets/skills_clean.json`、`assets/skills_clean.csv`。

## 免责

「检索新增」条目的安装命令 `npx skills add <仓库>` 为通用参考，请以各仓库 README 为准；原清单 20 条沿用原始已确认命令。本页为静态快照，不会自动刷新。
