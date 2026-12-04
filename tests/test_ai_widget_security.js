const fs = require("fs");
const path = require("path");
const assert = require("assert");
const vm = require("vm");

const widgetPath = path.resolve(__dirname, "..", "docs", "shell", "ai-widget.js");
const src = fs.readFileSync(widgetPath, "utf8");

const iifeStart = src.indexOf("(function () {");
const mountIdx = src.indexOf("  /* ---------- UI 挂载 ---------- */");
assert(iifeStart >= 0 && mountIdx > iifeStart, "找不到纯函数截取区间");

let head = src.slice(iifeStart, mountIdx);
head += "\nwindow.__sec = { DEFAULT_CFG, PRESETS, OFFICIAL_HOSTS, MAX_SAVED_SESSIONS, loadCfg, loadSessionStore, saveSessionStore, upsertSessionInStore, renderInlineMarkdown, renderMarkdown, resolveMarkdownHref };\n})();";

const localMap = {
  "hc-ai-local-key-v1": "sk-legacy-leak-test",
  "hc-ai-sessions-direct-v1": JSON.stringify({ activeId: "old", list: [{ id: "old", messages: [{ role: "user", content: "old" }] }] })
};
const sessionMap = {};

function makeStore(map) {
  return {
    getItem: (k) => (Object.prototype.hasOwnProperty.call(map, k) ? map[k] : null),
    setItem: (k, v) => { map[k] = String(v); },
    removeItem: (k) => { delete map[k]; }
  };
}

const sandbox = {
  window: { location: { pathname: "/hc-web/sql/", origin: "http://127.0.0.1", href: "http://127.0.0.1/hc-web/sql/" } },
  document: { querySelector: () => null, currentScript: null },
  localStorage: makeStore(localMap),
  sessionStorage: makeStore(sessionMap),
  URL, Date, Math, JSON, Array, String, Boolean, RegExp, encodeURIComponent, decodeURIComponent
};
vm.runInNewContext(head, sandbox);
const api = sandbox.window.__sec;

// 1. 默认配置最小化与内存密钥策略
assert.strictEqual(api.DEFAULT_CFG.storageMode, "memory", "默认存储应为 memory");
assert.strictEqual(api.DEFAULT_CFG.usePageCtx, false, "默认应关闭自动上传当前页");
assert.strictEqual(api.DEFAULT_CFG.useSiteRag, false, "默认应关闭自动站内检索");
assert(!api.PRESETS.some((p) => p.id === "custom"), "应移除 custom 任意地址预设");
assert.strictEqual(api.MAX_SAVED_SESSIONS, 8, "会话上限应为 8");

// 2. loadCfg 启动时清理遗留 localStorage 密钥与旧会话
api.loadCfg();
assert(!Object.prototype.hasOwnProperty.call(localMap, "hc-ai-local-key-v1"), "应自动清理遗留 localStorage 密钥");
assert(!Object.prototype.hasOwnProperty.call(localMap, "hc-ai-sessions-direct-v1"), "应自动清理遗留 localStorage 会话");

// 3. 会话仅存于 sessionStorage 且最多 8 条
let store = { activeId: null, list: [] };
for (let i = 1; i <= 12; i++) {
  const res = api.upsertSessionInStore(store, null, [{ role: "user", content: "问题 " + i }]);
  store = res.store;
  store.list[0].updatedAt = 1700000000000 + i * 1000;
}
api.saveSessionStore("direct", store);
assert(!Object.prototype.hasOwnProperty.call(localMap, "hc-ai-sessions-direct-v1"), "会话不得写入 localStorage");
const loaded = api.loadSessionStore("direct");
assert.strictEqual(loaded.list.length, 8, "会话列表应限制为 8 条");

// 4. Markdown XSS 与追踪图片拦截
const xssOut = api.renderMarkdown('<script>alert(1)</script><img src=x onerror=alert(1)>\n\n![tracker](https://evil.test/1x1.png)\n\n[xss](javascript:alert(1))\n\n[doc](https://example.com/a)');
assert(!xssOut.includes("<script>"), "原始 script 标签必须转义");
assert(!xssOut.includes("<img"), "Markdown 外部图片不得渲染为 img 标签");
assert(xssOut.includes("已拦截外部图片"), "应提示已拦截外部图片");
assert(!xssOut.includes("javascript:"), "危险协议链接不得渲染为 a href");
assert(xssOut.includes('rel="noopener noreferrer nofollow"'), "外链必须包含 noopener noreferrer nofollow");

// 5. 严格白名单校验与 API/CORS 隔离
assert(!src.includes("confirmedHosts[host] = true"), "不应保留非白名单域名确认放行逻辑");
const fetchBlocks = src.split('fetch(endpointCheck.url + "/chat/completions"').slice(1).map((s) => s.slice(0, 350));
assert.strictEqual(fetchBlocks.length, 3, "应覆盖全部 3 处第三方 API fetch 调用");
fetchBlocks.forEach((blk) => {
  assert(blk.includes('credentials: "omit"'), "第三方 API 请求必须禁用凭证: " + blk);
  assert(blk.includes('referrerPolicy: "no-referrer"'), "第三方 API 请求必须剥离 Referrer: " + blk);
});

console.log("AI_WIDGET_SECURITY_TESTS_OK");
