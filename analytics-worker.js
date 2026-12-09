// analytics-worker.js
// -----------------------------------------------------------------------------
// GitHub 热门 Agent Skills 清单 · 访问统计后端（Cloudflare Worker + Workers KV）
//
// 为什么需要后端：纯静态前端只能看到「自己这一次」的访问，无法跨访客汇总
// 总访问量（PV）与独立访客（UV）；客户端公网 IP 也无法由前端可靠获取并持久化。
// 因此 PV / UV / IP 统计必须由服务端在收到请求时记录。
//
// 隐私合规设计（对应《个人信息保护法》PIPL 与 GDPR 的最小必要原则）：
//   1. 原始 IP 不落盘：仅从请求头读取，立即计算脱敏网段与带密钥哈希后丢弃。
//      - IPv4 保留 /24（a.b.c.0/24）；IPv6 保留 /48。
//   2. 假名化：访客标识 = SHA-256(服务端密钥 + IP)，密钥通过 wrangler secret 注入，
//      不出现在代码、日志或响应中；不使用 Cookie、不读取 User-Agent、不生成设备指纹。
//   3. 每日轮换：按日 UV 使用 SHA-256(密钥 + 日期 + IP)，跨日不可关联。
//   4. 存储期限：所有含个人信息的键设置 90 天 TTL 自动删除；仅保留不可逆的聚合计数。
//   5. 目的限定：仅记录页面路径与类目参数，忽略 referrer 与标题；不用于广告、
//      用户画像或跨站追踪，不与第三方共享。
//   6. 用户权利：尊重请求头 DNT、页面「退出统计」开关；/stats 只返回聚合值与
//      脱敏网段，不暴露任何原始 IP。
//
// 已知限制：Workers KV 为最终一致，极高并发下 PV/UV 可能有少量少计；如需
// 精确计数，可把计数逻辑迁移到 Durable Objects（接口不变）。
//
// 端点：
//   OPTIONS /track, /stats   CORS 预检
//   POST    /track           上报一次访问（text/plain JSON；用 text/plain 避免预检）
//   GET     /stats           公开聚合数据 {pv, uv, todayPv, todayUv, lastIp, ...}
//   GET     /stats/detail    最近访问明细（脱敏），需 Authorization: Bearer <ADMIN_TOKEN>
//   DELETE  /stats           按管理员令牌清空统计（响应删除权）
// -----------------------------------------------------------------------------

const RETENTION_SECONDS = 90 * 24 * 60 * 60; // 90 天
const MAX_RECENT = 20;

function corsHeaders(request, env) {
  const origin = request.headers.get('Origin') || '';
  const allowed = (env.ALLOWED_ORIGIN || '').split(',').map(s => s.trim()).filter(Boolean);
  const ok = allowed.length === 0 || allowed.includes(origin);
  return {
    'Access-Control-Allow-Origin': ok ? (origin || '*') : (allowed[0] || 'null'),
    'Access-Control-Allow-Methods': 'GET,POST,DELETE,OPTIONS',
    'Access-Control-Allow-Headers': 'Content-Type,Authorization,DNT',
    'Access-Control-Max-Age': '86400',
    'Vary': 'Origin',
    'Cache-Control': 'no-store, private',
  };
}

function json(data, status, headers) {
  return new Response(JSON.stringify(data), {
    status,
    headers: { 'Content-Type': 'application/json; charset=utf-8', ...headers },
  });
}

async function sha256(text) {
  const buf = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(text));
  return Array.from(new Uint8Array(buf)).map(b => b.toString(16).padStart(2, '0')).join('');
}

// 仅返回脱敏网段，绝不返回完整 IP
function maskIp(ip) {
  if (!ip) return 'unknown';
  const v4 = ip.match(/^(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})$/);
  if (v4) return `${v4[1]}.${v4[2]}.${v4[3]}.0/24`;
  if (ip.includes(':')) {
    const groups = ip.split(':').filter(Boolean);
    return `${groups.slice(0, 3).join(':')}::/48`;
  }
  return 'unknown';
}

function clientIp(request) {
  return (request.headers.get('CF-Connecting-IP') ||
          (request.headers.get('X-Forwarded-For') || '').split(',')[0].trim() || '');
}

async function incr(kv, key, ttl, step = 1) {
  const cur = Number(await kv.get(key) || 0);
  const next = cur + step;
  const opts = ttl ? { expirationTtl: ttl } : undefined;
  await kv.put(key, String(next), opts);
  return next;
}

async function markOnce(kv, key, ttl) {
  // 返回 true 表示这是第一次出现（用于 UV 去重）
  if (await kv.get(key)) return false;
  await kv.put(key, '1', { expirationTtl: ttl });
  return true;
}

function adminOk(request, env) {
  const want = env.ADMIN_TOKEN || '';
  if (!want) return false;
  return (request.headers.get('Authorization') || '') === `Bearer ${want}`;
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    const path = url.pathname.replace(/\/+$/, '') || '/';
    const headers = corsHeaders(request, env);

    if (request.method === 'OPTIONS') {
      return new Response(null, { status: 204, headers });
    }
    if (!env.STATS) {
      return json({ error: 'KV binding STATS missing' }, 500, headers);
    }
    if (!env.ANALYTICS_SALT) {
      return json({ error: 'ANALYTICS_SALT secret missing' }, 500, headers);
    }

    const kv = env.STATS;
    const now = new Date();
    const day = now.toISOString().slice(0, 10);
    const salt = env.ANALYTICS_SALT;

    // ---------------- 上报 ----------------
    if (path === '/track' && request.method === 'POST') {
      // 服务端同样尊重 DNT：即使前端被篡改也不记录
      if (request.headers.get('DNT') === '1') {
        return new Response(null, { status: 204, headers });
      }
      const origin = request.headers.get('Origin') || '';
      const allowed = (env.ALLOWED_ORIGIN || '').split(',').map(s => s.trim()).filter(Boolean);
      if (allowed.length && origin && !allowed.includes(origin)) {
        return json({ error: 'origin not allowed' }, 403, headers);
      }

      let body = {};
      try { body = JSON.parse(await request.text() || '{}'); } catch (_) { /* 忽略非法负载 */ }
      // 只取最小字段；忽略 referrer / title / UA 等一切可识别信息
      const p = String(body.p || '').slice(0, 200).replace(/[?].*$/, '');
      const c = String(body.c || '').slice(0, 60);

      const ip = clientIp(request);
      const masked = maskIp(ip);
      const country = (request.cf && request.cf.country) || '—';
      const stableHash = ip ? (await sha256(`${salt}|visitor|${ip}`)).slice(0, 32) : '';
      const dailyHash = ip ? (await sha256(`${salt}|daily|${day}|${ip}`)).slice(0, 32) : '';
      const minuteKey = ip ? (await sha256(`${salt}|rl|${ip}|${p}|${Math.floor(Date.now() / 30000)}`)) : '';

      // 同一 IP + 同一路径 + 30 秒窗口内只计一次，抑制刷新刷量
      if (minuteKey && await kv.get(`rl:${minuteKey}`)) {
        return new Response(null, { status: 204, headers });
      }
      if (minuteKey) await kv.put(`rl:${minuteKey}`, '1', { expirationTtl: 60 });

      await incr(kv, 'pv:total', 0);                       // 聚合总访问量，长期保留
      await incr(kv, `pv:${day}`, RETENTION_SECONDS);      // 当日 PV，90 天过期
      if (stableHash && await markOnce(kv, `uv:all:${stableHash}`, RETENTION_SECONDS)) {
        await incr(kv, 'uv:all:count', 0);                 // 90 天滚动窗口独立访客
      }
      if (dailyHash && await markOnce(kv, `uv:${day}:${dailyHash}`, RETENTION_SECONDS)) {
        await incr(kv, `uv:${day}:count`, RETENTION_SECONDS);
      }

      // 最近访问明细：只存脱敏网段 + 国家 + 时间 + 路径，原始 IP 不落盘
      let recent = [];
      try { recent = JSON.parse(await kv.get('ips:recent') || '[]'); } catch (_) { recent = []; }
      recent.unshift({ ip: masked, country, at: now.toISOString(), path: p, cat: c });
      recent = recent.slice(0, MAX_RECENT);
      await kv.put('ips:recent', JSON.stringify(recent), { expirationTtl: RETENTION_SECONDS });

      return new Response(null, { status: 204, headers });
    }

    // ---------------- 聚合数据（公开） ----------------
    if (path === '/stats' && request.method === 'GET') {
      const [pv, uv, todayPv, todayUv, recentRaw] = await Promise.all([
        kv.get('pv:total'), kv.get('uv:all:count'),
        kv.get(`pv:${day}`), kv.get(`uv:${day}:count`), kv.get('ips:recent'),
      ]);
      let lastIp = '—';
      try {
        const arr = JSON.parse(recentRaw || '[]');
        if (arr.length) lastIp = arr[0].ip || '—';
      } catch (_) { /* noop */ }
      return json({
        pv: Number(pv || 0),
        uv: Number(uv || 0),
        todayPv: Number(todayPv || 0),
        todayUv: Number(todayUv || 0),
        lastIp,
        date: day,
        uvWindowDays: 90,
        retentionDays: 90,
        updatedAt: now.toISOString(),
      }, 200, headers);
    }

    // ---------------- 明细（管理员，需令牌） ----------------
    if (path === '/stats/detail' && request.method === 'GET') {
      if (!adminOk(request, env)) return json({ error: 'unauthorized' }, 401, headers);
      let recent = [];
      try { recent = JSON.parse(await kv.get('ips:recent') || '[]'); } catch (_) { recent = []; }
      return json({ recent, note: '仅含脱敏 IP 网段，原始 IP 从未存储' }, 200, headers);
    }

    // ---------------- 删除权 / 清空 ----------------
    if (path === '/stats' && request.method === 'DELETE') {
      if (!adminOk(request, env)) return json({ error: 'unauthorized' }, 401, headers);
      const keys = ['pv:total', 'uv:all:count', 'ips:recent'];
      const list = await kv.list({ prefix: '' });
      for (const k of list.keys) keys.push(k.name);
      for (const k of new Set(keys)) await kv.delete(k);
      return json({ ok: true, deleted: new Set(keys).size }, 200, headers);
    }

    return json({ error: 'not found' }, 404, headers);
  },
};
