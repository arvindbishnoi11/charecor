// cdp_probe.mjs — headless browser QA: load the preview, report state + screenshot.
// usage: node scripts/cdp_probe.mjs [url] [waitMs] [outPng]
import { spawn } from 'node:child_process';
import { writeFileSync } from 'node:fs';
import WebSocket from 'ws';

const URL_ = process.argv[2] || 'http://127.0.0.1:8080/';
const WAIT = +(process.argv[3] || 12000);
const OUT = process.argv[4] || '/tmp/cdp_shot.png';
const PORT = 9333;

const chrome = spawn('/tmp/chromium', [
  '--headless', '--no-sandbox', '--disable-gpu', '--disable-dev-shm-usage',
  '--enable-unsafe-swiftshader', '--hide-scrollbars',
  `--remote-debugging-port=${PORT}`, '--window-size=1400,900',
  '--no-first-run', '--no-default-browser-check',
  'about:blank',
], { env: { ...process.env, LD_LIBRARY_PATH: '/tmp/al2023libs/lib' }, stdio: ['ignore', 'ignore', 'pipe'] });

let chromeErr = '';
chrome.stderr.on('data', (d) => { chromeErr += d; });

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function targets() {
  for (let i = 0; i < 50; i++) {
    try {
      const r = await fetch(`http://127.0.0.1:${PORT}/json/list`);
      const list = await r.json();
      const page = list.find((t) => t.type === 'page');
      if (page) return page;
    } catch { /* not up yet */ }
    await sleep(200);
  }
  throw new Error('CDP not available\n' + chromeErr.slice(-800));
}

const page = await targets();
const ws = new WebSocket(page.webSocketDebuggerUrl, { perMessageDeflate: false });
await new Promise((res, rej) => { ws.on('open', res); ws.on('error', rej); });

let id = 0;
const pending = new Map();
const consoleLines = [];
const exceptions = [];

ws.on('message', (data) => {
  const msg = JSON.parse(data);
  if (msg.id && pending.has(msg.id)) {
    const { res, rej } = pending.get(msg.id);
    pending.delete(msg.id);
    msg.error ? rej(new Error(JSON.stringify(msg.error))) : res(msg.result);
    return;
  }
  if (msg.method === 'Runtime.consoleAPICalled') {
    const text = (msg.params.args || []).map((a) => a.value ?? a.description ?? '').join(' ');
    consoleLines.push(`${msg.params.type}: ${text}`);
  }
  if (msg.method === 'Runtime.exceptionThrown') {
    const d = msg.params.exceptionDetails;
    exceptions.push(d.exception?.description || d.text);
  }
});

function send(method, params = {}) {
  const mid = ++id;
  ws.send(JSON.stringify({ id: mid, method, params }));
  return new Promise((res, rej) => pending.set(mid, { res, rej }));
}

await send('Runtime.enable');
await send('Page.enable');
await send('Page.navigate', { url: URL_ });
await sleep(WAIT);

const probe = await send('Runtime.evaluate', {
  expression: `JSON.stringify({
    ready: window.__app?.state?.ready ?? null,
    pill: document.getElementById('load-pill')?.textContent ?? null,
    pillHidden: document.getElementById('load-pill')?.classList?.contains('hidden') ?? null,
    err: document.getElementById('errtoast')?.textContent ?? null,
    loadingGone: !document.getElementById('loading'),
    model: !!window.__app?.state?.model,
    modelChildren: window.__app?.state?.model ? window.__app.state.model.children.length : 0,
    player: !!window.__app?.state?.player,
    clips: window.__app?.state?.player ? window.__app.state.player.clips.size : 0,
    baseClip: window.__app?.state?.player?.baseName ?? null,
    current: window.__app?.state?.current?.name ?? null,
    sidebarRows: document.querySelectorAll('.clip').length,
    canvas: (() => { const c = document.querySelector('#viewport canvas'); return c ? c.width + 'x' + c.height : null; })(),
    renderer: (() => { try { const r = window.__app?.renderer; return r ? r.getContext().getParameter(r.getContext().VERSION) : null; } catch(e) { return 'err:' + e.message; } })()
  })`,
  returnByValue: true,
});
console.log('STATE:', probe.result.value);

const shot = await send('Page.captureScreenshot', { format: 'png' });
writeFileSync(OUT, Buffer.from(shot.data, 'base64'));
console.log('SCREENSHOT:', OUT);

console.log('CONSOLE (last 25):');
for (const l of consoleLines.slice(-25)) console.log(' ', l);
console.log('EXCEPTIONS:');
for (const e of exceptions) console.log(' ', e);

ws.close();
chrome.kill('SIGKILL');
process.exit(0);
