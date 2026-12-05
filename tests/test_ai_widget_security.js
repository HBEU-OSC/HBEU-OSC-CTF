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
head += "\nwindow.__sec = { DEFAULT_CFG, PRESETS, OFFICIAL_HOSTS, MAX_SAVED_SESSIONS, loadCfg, loadSessionStore, saveSessionStore, upsertSessionInStore, renderInlineMarkdown, renderMarkdown, resolveMarkdownHref, extractHost, validateEndpoint, resolveAuthHeader, loadSessionKey, saveSessionKey, toBase64Url, buildOpenRouterAuthUrl };\n})();";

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
  URL, Date, Math, JSON, Array, String, Boolean, RegExp, encodeURIComponent, decodeURIComponent, btoa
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
  assert(blk.includes('redirect: "error"'), "第三方 API 请求必须禁止自动重定向: " + blk);
});

// 6. 端点 URL 严格校验与预设绑定
assert.strictEqual(api.validateEndpoint("https://user:pass@api.deepseek.com/v1", "deepseek").ok, false, "应拒绝包含凭据段的 URL");
assert.strictEqual(api.validateEndpoint("https://api.deepseek.com/v1?foo=bar", "deepseek").ok, false, "应拒绝包含查询参数的 URL");
assert.strictEqual(api.validateEndpoint("https://api.deepseek.com/v1#frag", "deepseek").ok, false, "应拒绝包含锚点的 URL");
assert.strictEqual(api.validateEndpoint("https://api.deepseek.com/evil", "deepseek").ok, false, "非本地预设应锁定官方路径");
assert.strictEqual(api.validateEndpoint("https://api.openai.com/v1", "ollama").ok, false, "Ollama 预设不得指向外网域名");
const dsCheck = api.validateEndpoint("https://api.deepseek.com/v1", "deepseek");
const oaCheck = api.validateEndpoint("https://api.openai.com/v1", "openai");
const olCheck = api.validateEndpoint("http://127.0.0.1:11434/v1", "ollama");
assert.strictEqual(dsCheck.ok, true, "官方 DeepSeek 预设应放行");
assert.strictEqual(oaCheck.ok, true, "官方 OpenAI 预设应放行");
assert.strictEqual(olCheck.ok, true, "本地 Ollama 回环地址应放行");

// 7. 密钥 Host 隔离与防跨端点/明文回环泄露
assert.strictEqual(api.resolveAuthHeader("sk-test-1234", "api.deepseek.com", dsCheck), "Bearer sk-test-1234", "匹配 Host 的 HTTPS 请求应携带 Authorization");
assert.strictEqual(api.resolveAuthHeader("sk-test-1234", "api.deepseek.com", oaCheck), "", "切换不同厂商 Host 时不得发送旧 Key");
assert.strictEqual(api.resolveAuthHeader("sk-test-1234", "api.deepseek.com", olCheck), "", "本地 HTTP 回环不得发送云端 Key");
api.saveSessionKey("sk-session-bound", "api.deepseek.com");
assert.strictEqual(api.loadSessionKey("api.deepseek.com"), "sk-session-bound", "同 Host 应可读取 session Key");
assert.strictEqual(api.loadSessionKey("api.openai.com"), "", "跨 Host 不得读取其他厂商 session Key");
assert.strictEqual(api.loadSessionKey("127.0.0.1"), "", "本地回环不得读取云端 session Key");

// 8. 笔记预览 iframe 沙箱隔离
assert(src.includes('sandbox="allow-scripts allow-modals"'), "笔记预览回退 iframe 必须启用 sandbox 隔离");
assert(!src.includes("allow-same-origin"), "笔记预览回退 iframe 不得启用 allow-same-origin");

// 9. OpenRouter 官方预设与 PKCE 安全校验
assert.strictEqual(api.OFFICIAL_HOSTS["openrouter.ai"], true, "白名单应包含 openrouter.ai");
const orPreset = api.PRESETS.find((p) => p.id === "openrouter");
assert(orPreset && orPreset.model === "openrouter/free", "应包含 OpenRouter 免费预设");
const orCheck = api.validateEndpoint("https://openrouter.ai/api/v1", "openrouter");
assert.strictEqual(orCheck.ok, true, "官方 OpenRouter 预设应放行");
assert.strictEqual(api.validateEndpoint("https://openrouter.ai/v2", "openrouter").ok, false, "OpenRouter 非官方路径应拦截");
assert.strictEqual(api.resolveAuthHeader("sk-or-v1-test", "openrouter.ai", orCheck), "Bearer sk-or-v1-test", "OpenRouter 匹配 Host 应携带 Key");
assert.strictEqual(api.resolveAuthHeader("sk-or-v1-test", "openrouter.ai", dsCheck), "", "OpenRouter Key 不得发送给 DeepSeek");

const b64u = api.toBase64Url(new Uint8Array([251, 255, 191]));
assert(!/[+/=]/.test(b64u), "PKCE base64url 不得包含 + / =");
const orAuthUrl = api.buildOpenRouterAuthUrl("https://example.com/hc-web/?code=stale&a=1#sec", "chal_123");
assert(orAuthUrl.startsWith("https://openrouter.ai/auth?"), "OpenRouter 授权页必须指向官方域名");
assert(!decodeURIComponent(orAuthUrl).includes("code=stale"), "callback_url 应剥离旧 code 参数");
assert(orAuthUrl.includes("code_challenge=chal_123") && orAuthUrl.includes("code_challenge_method=S256"), "授权页必须使用 S256 PKCE");

const oauthFetchIdx = src.indexOf('fetch("https://openrouter.ai/api/v1/auth/keys"');
assert(oauthFetchIdx > 0, "应存在 OpenRouter OAuth 换取 Key 请求");
const oauthFetchBlk = src.slice(oauthFetchIdx, oauthFetchIdx + 320);
assert(oauthFetchBlk.includes('credentials: "omit"'), "OAuth 换 Key 请求必须禁用凭证");
assert(oauthFetchBlk.includes('referrerPolicy: "no-referrer"'), "OAuth 换 Key 请求必须剥离 Referrer");
assert(oauthFetchBlk.includes('redirect: "error"'), "OAuth 换 Key 请求必须禁用重定向");

assert(src.includes("if (e.origin !== window.location.origin) return;"), "OAuth 弹窗消息监听必须严格校验同源 origin");
assert(src.includes("e.source !== pendingOrAuthWin"), "OAuth 弹窗消息监听必须校验窗口来源");
const shellSrc = fs.readFileSync(path.resolve(__dirname, "..", "docs", "shell", "shell.js"), "utf8");
assert(shellSrc.includes('postMessage({ type: "hc-ai-or-code", code: orCode }, window.location.origin)'), "OAuth 弹窗回传必须限定 targetOrigin 为 window.location.origin");
assert(!shellSrc.includes('postMessage({ type: "hc-ai-or-code", code: orCode }, "*")'), "OAuth 弹窗回传不得使用通配符 targetOrigin");

// 10. 国内免费预设推荐模型胶囊校验
const sfPreset = api.PRESETS.find((p) => p.id === "siliconflow");
const zpPreset = api.PRESETS.find((p) => p.id === "zhipu");
assert(sfPreset && Array.isArray(sfPreset.quickModels) && sfPreset.quickModels.some((m) => m.id === "Qwen/Qwen2.5-7B-Instruct"), "硅基流动预设应包含推荐免费模型");
assert(zpPreset && Array.isArray(zpPreset.quickModels) && zpPreset.quickModels.some((m) => m.id === "glm-4-flash"), "智谱预设应包含 glm-4-flash 免费模型");
assert(orPreset && Array.isArray(orPreset.quickModels) && orPreset.quickModels.some((m) => m.id === "openrouter/free"), "OpenRouter 预设应包含自动免费路由");

console.log("AI_WIDGET_SECURITY_TESTS_OK");
