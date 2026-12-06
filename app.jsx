const { useState, useMemo, useEffect, useRef, useCallback } = React;

const DATA = window.SKILLS_DATA;
const SKILLS = DATA.skills;
const TOTAL = SKILLS.length;

/* ---------- 数据处理 ---------- */

function parseStars(label) {
  const m = String(label).match(/([\d.]+)\s*(万|千|k|w)?/i);
  if (!m) return 0;
  const n = parseFloat(m[1]);
  const unit = m[2];
  if (unit === "万" || unit === "w") return Math.round(n * 10000);
  if (unit === "千" || unit === "k") return Math.round(n * 1000);
  return Math.round(n);
}

const CATEGORIES = (() => {
  const seen = new Map();
  SKILLS.forEach((s) => {
    if (!seen.has(s.category)) seen.set(s.category, 0);
    seen.set(s.category, seen.get(s.category) + 1);
  });
  return Array.from(seen.entries()).map(([name, count], i) => ({
    name,
    count,
    code: "C-" + String(i + 1).padStart(2, "0"),
  }));
})();

const CAT_CODE = CATEGORIES.reduce((acc, c) => ((acc[c.name] = c.code), acc), {});

const AUDIENCES = (() => {
  const map = new Map();
  SKILLS.forEach((s) => map.set(s.audience, (map.get(s.audience) || 0) + 1));
  return Array.from(map.entries())
    .sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0], "zh"))
    .map(([name]) => name);
})();

const STAR_RANK = (() => {
  const sorted = [...SKILLS].sort((a, b) => parseStars(b.stars) - parseStars(a.stars));
  const map = {};
  sorted.forEach((s, i) => (map[s.name] = i + 1));
  return map;
})();

const LOG_MIN = Math.log10(Math.min(...SKILLS.map((s) => parseStars(s.stars))));
const LOG_MAX = Math.log10(Math.max(...SKILLS.map((s) => parseStars(s.stars))));

function scaleWidth(skill) {
  const v = Math.log10(parseStars(skill.stars));
  const pct = (v - LOG_MIN) / (LOG_MAX - LOG_MIN || 1);
  return Math.max(7, Math.round(pct * 100));
}

const SORTS = {
  "星数 高→低": (a, b) => parseStars(b.stars) - parseStars(a.stars),
  "星数 低→高": (a, b) => parseStars(a.stars) - parseStars(b.stars),
  "名称 A→Z": (a, b) => a.name.localeCompare(b.name),
  "按类目归并": (a, b) =>
    CAT_CODE[a.category].localeCompare(CAT_CODE[b.category]) ||
    parseStars(b.stars) - parseStars(a.stars),
};

/* ---------- 小图标 ---------- */

function SearchIcon() {
  return (
    <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">
      <circle cx="10.5" cy="10.5" r="6.5" />
      <line x1="15.5" y1="15.5" x2="21" y2="21" strokeLinecap="square" />
    </svg>
  );
}

/* ---------- 组件 ---------- */

function Masthead() {
  return (
    <header className="masthead">
      <div className="mast-brand">
        <span className="mast-mark" aria-hidden="true"></span>
        Agent Skills Archive / 技能档案
      </div>
      <div className="mast-meta">
        <span>检索引擎 <b>GitHub</b></span>
        <span>归档 <b>2026.12</b></span>
      </div>
    </header>
  );
}

function Hero({ activeCategory, onPickCategory }) {
  return (
    <section className="hero">
      <div>
        <p className="eyebrow">Catalogue 2026 / 精选索引</p>
        <h1>
          GitHub 热门
          <span className="line-2">
            <span className="mark-hl">Agent Skills</span>
          </span>
        </h1>
        <p className="dek">
          这里收录 <strong>20 个开源技能仓库</strong>，按用途分成 {CATEGORIES.length} 类：从官方格式范本、方法论框架，
          到工程实战、调研分析与单点提效工具。星数为检索时的大致数量，选之前先看它到底解决什么问题。
        </p>
        <div className="hero-meta">
          <span>共 {TOTAL} 条</span>
          <span>{CATEGORIES.length} 个类目</span>
          <span>全部开源免费</span>
          <span>MIT / Apache 2.0 为主</span>
        </div>
      </div>

      <aside className="index-panel" aria-label="按类目索引">
        <div className="index-head">
          <span>索引 / Index</span>
          <span>条数</span>
        </div>
        {CATEGORIES.map((c) => (
          <button
            key={c.name}
            className={"idx-row" + (activeCategory === c.name ? " is-active" : "")}
            onClick={() => onPickCategory(activeCategory === c.name ? "全部" : c.name)}
            aria-pressed={activeCategory === c.name}
          >
            <span className="idx-code">{c.code}</span>
            <span className="idx-name">{c.name}</span>
            <span className="idx-count">{String(c.count).padStart(2, "0")}</span>
          </button>
        ))}
        <div className="idx-total">
          <span>合计</span>
          <b>{String(TOTAL).padStart(2, "0")}</b>
        </div>
      </aside>
    </section>
  );
}

function Controls({ query, setQuery, category, setCategory, audience, setAudience, sort, setSort, searchRef }) {
  return (
    <div className="controls">
      <div className="control-grid">
        <label className="search">
          <SearchIcon />
          <input
            ref={searchRef}
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="搜仓库名、用途或安装命令…"
            aria-label="搜索技能"
          />
          <kbd>/</kbd>
        </label>

        <div className="select-wrap">
          <select value={audience} onChange={(e) => setAudience(e.target.value)} aria-label="按适用人群筛选">
            <option value="全部">适用人群：全部</option>
            {AUDIENCES.map((a) => (
              <option key={a} value={a}>{a}</option>
            ))}
          </select>
        </div>

        <div className="select-wrap">
          <select value={sort} onChange={(e) => setSort(e.target.value)} aria-label="排序方式">
            {Object.keys(SORTS).map((k) => (
              <option key={k} value={k}>{k}</option>
            ))}
          </select>
        </div>
      </div>

      <div className="chip-row" role="group" aria-label="按类目筛选">
        <button
          className={"chip" + (category === "全部" ? " is-active" : "")}
          onClick={() => setCategory("全部")}
          aria-pressed={category === "全部"}
        >
          全部 <em>{TOTAL}</em>
        </button>
        {CATEGORIES.map((c) => (
          <button
            key={c.name}
            className={"chip" + (category === c.name ? " is-active" : "")}
            onClick={() => setCategory(category === c.name ? "全部" : c.name)}
            aria-pressed={category === c.name}
          >
            {c.name} <em>{c.count}</em>
          </button>
        ))}
      </div>
    </div>
  );
}

function SkillCard({ skill, showInstall, copied, onCopy }) {
  const rank = STAR_RANK[skill.name];
  return (
    <article className="card" data-screen-label={"card-" + skill.name}>
      <div className="card-top">
        <span className="rank">No.{String(rank).padStart(2, "0")}</span>
        <span className="cat-tag">
          <i>{CAT_CODE[skill.category]}</i>
          {skill.category}
        </span>
        <span className="aud">{skill.audience}</span>
      </div>

      <h2 className="repo">
        <a href={skill.url} target="_blank" rel="noreferrer">
          {skill.name}
          <span className="arrow" aria-hidden="true">↗</span>
        </a>
      </h2>

      <p className="desc">{skill.desc}</p>

      <div className="scale-row" title={"星数 " + skill.stars}>
        <span className="scale" aria-hidden="true">
          <span className="scale-fill" style={{ width: scaleWidth(skill) + "%" }}></span>
        </span>
        <span className="stars">{skill.stars}</span>
      </div>

      {showInstall && (
        <div className="install">
          <code title={skill.install}>{skill.install}</code>
          <button
            className={"copy" + (copied === skill.name ? " is-done" : "")}
            onClick={() => onCopy(skill)}
            aria-label={"复制 " + skill.name + " 的安装命令"}
          >
            {copied === skill.name ? "已复制" : "复制"}
          </button>
        </div>
      )}
    </article>
  );
}

function App() {
  const [t, setTweak] = useTweaks(window.TWEAK_DEFAULTS);

  const [query, setQuery] = useState("");
  const [category, setCategory] = useState("全部");
  const [audience, setAudience] = useState("全部");
  const [sort, setSort] = useState("星数 高→低");
  const [copied, setCopied] = useState(null);
  const [toast, setToast] = useState("");
  const searchRef = useRef(null);
  const toastTimer = useRef(null);

  useEffect(() => {
    const onKey = (e) => {
      if (e.key === "/" && document.activeElement !== searchRef.current) {
        e.preventDefault();
        searchRef.current && searchRef.current.focus();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const visible = useMemo(() => {
    const q = query.trim().toLowerCase();
    const list = SKILLS.filter((s) => {
      if (category !== "全部" && s.category !== category) return false;
      if (audience !== "全部" && s.audience !== audience) return false;
      if (!q) return true;
      return [s.name, s.desc, s.audience, s.category, s.install]
        .join(" ")
        .toLowerCase()
        .includes(q);
    });
    return list.sort(SORTS[sort]);
  }, [query, category, audience, sort]);

  const isFiltered = query.trim() || category !== "全部" || audience !== "全部";

  const reset = () => {
    setQuery("");
    setCategory("全部");
    setAudience("全部");
  };

  const copy = useCallback(async (skill) => {
    const text = skill.install;
    try {
      await navigator.clipboard.writeText(text);
    } catch (err) {
      const ta = document.createElement("textarea");
      ta.value = text;
      ta.style.position = "fixed";
      ta.style.opacity = "0";
      document.body.appendChild(ta);
      ta.select();
      document.execCommand("copy");
      document.body.removeChild(ta);
    }
    setCopied(skill.name);
    setToast("已复制安装命令");
    clearTimeout(toastTimer.current);
    toastTimer.current = setTimeout(() => {
      setCopied(null);
      setToast("");
    }, 1800);
  }, []);

  const accent = t.accentColor || "#D8F24A";
  const accentInk = (() => {
    const h = accent.replace("#", "");
    const r = parseInt(h.slice(0, 2), 16),
      g = parseInt(h.slice(2, 4), 16),
      b = parseInt(h.slice(4, 6), 16);
    const l = (0.299 * r + 0.587 * g + 0.114 * b) / 255;
    return l > 0.62 ? "#191C18" : "#FBFAF4";
  })();

  return (
    <div
      className="shell"
      data-density={t.density || "标准"}
      style={{ "--accent": accent, "--accent-ink": accentInk, "--accent-soft": accent + "55" }}
    >
      <Masthead />

      <Hero activeCategory={category} onPickCategory={setCategory} />

      <Controls
        query={query}
        setQuery={setQuery}
        category={category}
        setCategory={setCategory}
        audience={audience}
        setAudience={setAudience}
        sort={sort}
        setSort={setSort}
        searchRef={searchRef}
      />

      <div className="result-bar">
        <span aria-live="polite">
          显示 <b>{visible.length}</b> / {TOTAL} 条
          {category !== "全部" && <> · 类目 <b>{category}</b></>}
          {audience !== "全部" && <> · 人群 <b>{audience}</b></>}
          {query.trim() && <> · 关键词 <b>“{query.trim()}”</b></>}
        </span>
        {isFiltered && (
          <button className="reset" onClick={reset}>清空筛选</button>
        )}
      </div>

      <section className="grid" aria-label="技能清单">
        {visible.map((s) => (
          <SkillCard
            key={s.name}
            skill={s}
            showInstall={t.showInstall !== false}
            copied={copied}
            onCopy={copy}
          />
        ))}

        {visible.length === 0 && (
          <div className="empty">
            <h3>没有匹配的条目</h3>
            <p>换个关键词，或把类目和适用人群放宽一点。</p>
            <button onClick={reset}>清空筛选，看全部 20 条</button>
          </div>
        )}
      </section>

      <footer className="footer">
        <p>
          <b>数据说明</b>　星数为 2026-12 检索所得，波动较大，仅供参考；条目信息来自各仓库自述。
        </p>
        <p>
          <b>使用提示</b>　按 <b>/</b> 聚焦搜索 · 点安装命令右侧按钮可直接复制
        </p>
      </footer>

      <div
        aria-live="polite"
        style={{
          position: "fixed",
          left: "50%",
          bottom: 28,
          transform: "translateX(-50%) translateY(" + (toast ? "0" : "12px") + ")",
          opacity: toast ? 1 : 0,
          pointerEvents: "none",
          transition: "opacity .18s ease, transform .18s ease",
          background: "#191C18",
          color: "#FBFAF4",
          fontFamily: "var(--mono)",
          fontSize: 11,
          letterSpacing: "0.06em",
          padding: "9px 16px",
          zIndex: 60,
          borderLeft: "4px solid " + accent,
          whiteSpace: "nowrap",
        }}
      >
        {toast || "　"}
      </div>

      <TweaksPanel>
        <TweakSection label="外观" />
        <TweakColor
          label="强调色"
          value={accent}
          options={["#D8F24A", "#FF7A45", "#5B7CFA"]}
          onChange={(v) => setTweak("accentColor", v)}
        />
        <TweakRadio
          label="卡片密度"
          value={t.density}
          options={["标准", "紧凑"]}
          onChange={(v) => setTweak("density", v)}
        />
        <TweakToggle
          label="显示安装命令"
          value={t.showInstall !== false}
          onChange={(v) => setTweak("showInstall", v)}
        />
      </TweaksPanel>
    </div>
  );
}

ReactDOM.createRoot(document.getElementById("root")).render(<App />);
