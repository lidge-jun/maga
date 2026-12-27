#!/usr/bin/env node
/**
 * MAGA Zero-Dependency CDP Probe (Node 22+ built-in WebSocket + fetch)
 * Launches system Chrome/Edge headless, captures 1440x900 & 390x844 PNG evidence,
 * intercepts console/page/WebGPU uncaptured errors, detects SwiftShader software renderer,
 * audits HUD viewport clipping, and reads window.__MAGA_QA__ / window.__OPENGAME_QA__ / window.__GAME_DIAGNOSTICS__
 * twice to measure whether the game loop, the fixed-step simulation and draw calls are advancing.
 * Then it plays: starts the game, holds real keys, measures simulation ticks again, retries, and captures the
 * <canvas> without the HTML around it, so HUD text cannot hide a blank canvas.
 *
 * Prints one JSON object on stdout. Exit codes: 0 = probe completed, 1 = FAIL (see "reason"),
 * 2 = usage error, 3 = NOT_RUN (this Node.js build has no WebSocket/fetch).
 */

import { spawn } from 'node:child_process';
import { createHash } from 'node:crypto';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';

function parseArgs(argv) {
  const out = { browser: '', url: '', captureDir: '', userDataDir: '', timeoutMs: 55000 };
  for (let i = 0; i < argv.length; i += 1) {
    const k = argv[i];
    if (k === '--browser') out.browser = argv[++i] || '';
    else if (k === '--url') out.url = argv[++i] || '';
    else if (k === '--capture-dir') out.captureDir = argv[++i] || '';
    else if (k === '--user-data-dir') out.userDataDir = argv[++i] || '';
    else if (k === '--timeout-ms') out.timeoutMs = Number(argv[++i]) || out.timeoutMs;
  }
  return out;
}

function sha256Buffer(buf) {
  return createHash('sha256').update(buf).digest('hex');
}

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

/** Expected failure with a machine-readable reason (reported as structured JSON, not a stack trace). */
class ProbeFailure extends Error {
  constructor(reason, message) {
    super(message);
    this.reason = reason;
  }
}

// Owned by this process so finally blocks, signals and the watchdog all clean up the same resources.
const owned = { proc: null, userDataDir: '', ws: null };
let cleanupPromise = null;

async function doCleanup() {
  try {
    owned.ws?.close();
  } catch {}
  const { proc, userDataDir } = owned;
  if (proc && proc.pid && proc.exitCode === null && proc.signalCode === null) {
    const exited = new Promise((resolve) => proc.once('exit', resolve));
    proc.kill('SIGTERM');
    await Promise.race([exited, sleep(2500)]);
    if (proc.exitCode === null && proc.signalCode === null) {
      proc.kill('SIGKILL');
      await Promise.race([exited, sleep(1500)]);
    }
  }
  if (userDataDir) {
    // Chrome helpers can flush files for a moment after the main process exits
    for (let i = 0; i < 20 && fs.existsSync(userDataDir); i += 1) {
      try {
        fs.rmSync(userDataDir, { recursive: true, force: true });
      } catch {}
      if (fs.existsSync(userDataDir)) await sleep(150);
    }
  }
}

function cleanup() {
  cleanupPromise ??= doCleanup();
  return cleanupPromise;
}

async function emitAndExit(result, code) {
  await cleanup();
  await new Promise((resolve) => process.stdout.write(JSON.stringify(result, null, 2) + '\n', resolve));
  process.exit(code);
}

for (const [signal, code] of [['SIGINT', 130], ['SIGTERM', 143]]) {
  process.on(signal, () => {
    void cleanup().finally(() => process.exit(code));
  });
}

async function launchChrome(browserPath, requestedUserDataDir) {
  owned.userDataDir = requestedUserDataDir || fs.mkdtempSync(path.join(os.tmpdir(), 'maga-cdp-'));
  const args = [
    '--headless=new',
    '--remote-debugging-port=0',
    `--user-data-dir=${owned.userDataDir}`,
    '--no-first-run',
    '--no-default-browser-check',
    '--disable-background-networking',
    '--disable-extensions',
    '--mute-audio',
    '--autoplay-policy=no-user-gesture-required',
  ];
  // Never touch the user's credential store: a fresh or CI HOME would block on a keychain prompt.
  if (process.platform === 'darwin') args.push('--use-mock-keychain');
  if (process.platform === 'linux') {
    args.push('--password-store=basic', '--enable-unsafe-swiftshader');
    if (process.env.CI) {
      args.push('--no-sandbox', '--disable-dev-shm-usage', '--use-gl=angle', '--use-angle=swiftshader');
    }
  }
  args.push('about:blank');

  const proc = spawn(browserPath, args, { stdio: ['ignore', 'ignore', 'pipe'] });
  owned.proc = proc;

  return new Promise((resolve, reject) => {
    let stderrBuf = '';
    const fail = (message) => {
      clearTimeout(timer);
      reject(new ProbeFailure('BROWSER_LAUNCH_FAILED', `${message} stderr=${stderrBuf.slice(0, 400)}`));
    };
    const timer = setTimeout(() => fail('Timed out waiting for Chrome DevTools WS endpoint.'), 15000);
    proc.stderr.on('data', (chunk) => {
      stderrBuf = (stderrBuf + chunk.toString('utf8')).slice(-8000);
      const m = stderrBuf.match(/DevTools listening on (ws:\/\/[^\s]+)/);
      if (m) {
        clearTimeout(timer);
        resolve(m[1]);
      }
    });
    proc.on('error', (err) => fail(`Could not start browser: ${err.message}.`));
    proc.on('exit', (code) => fail(`Chrome exited early with code ${code}.`));
  });
}

class CdpClient {
  constructor(ws) {
    this.ws = ws;
    this.nextId = 1;
    this.pending = new Map();
    this.listeners = new Map();

    ws.addEventListener('close', () => {
      for (const { reject } of this.pending.values()) {
        reject(new ProbeFailure('BROWSER_DISCONNECTED', 'Browser closed the DevTools connection.'));
      }
      this.pending.clear();
    });
    ws.addEventListener('message', (event) => {
      const msg = JSON.parse(String(event.data));
      if (msg.id && this.pending.has(msg.id)) {
        const { resolve, reject } = this.pending.get(msg.id);
        this.pending.delete(msg.id);
        if (msg.error) reject(new Error(`${msg.error.code}: ${msg.error.message}`));
        else resolve(msg.result);
      } else if (msg.method) {
        const list = this.listeners.get(msg.method) || [];
        for (const fn of list) fn(msg.params || {});
      }
    });
  }

  on(method, fn) {
    const list = this.listeners.get(method) || [];
    list.push(fn);
    this.listeners.set(method, list);
  }

  send(method, params = {}, sessionId = undefined) {
    const id = this.nextId++;
    const payload = { id, method, params };
    if (sessionId) payload.sessionId = sessionId;
    return new Promise((resolve, reject) => {
      this.pending.set(id, { resolve, reject });
      this.ws.send(JSON.stringify(payload));
    });
  }
}

async function openWs(wsUrl) {
  return new Promise((resolve, reject) => {
    const ws = new WebSocket(wsUrl);
    owned.ws = ws;
    ws.addEventListener('open', () => resolve(new CdpClient(ws)), { once: true });
    ws.addEventListener(
      'error',
      () => reject(new ProbeFailure('BROWSER_DISCONNECTED', 'Could not connect to the DevTools endpoint.')),
      { once: true },
    );
  });
}

/** Visible HUD controls that overflow the viewport. Runs inside the page. */
function auditClipping(vw, vh) {
  const isVisible = (el) => {
    // checkVisibility() handles position:fixed, unlike offsetParent which is always null for fixed elements
    if (!el.checkVisibility({ checkOpacity: true, checkVisibilityCSS: true })) return false;
    const r = el.getBoundingClientRect();
    return r.width > 0 && r.height > 0;
  };
  const overflows = (r) => r.left < -1 || r.top < -1 || r.right > vw + 1 || r.bottom > vh + 1;
  // Items inside a scrollable strip are reachable by scrolling, so the strip itself is what must fit
  const scrollParent = (el) => {
    for (let p = el.parentElement; p && p !== document.body; p = p.parentElement) {
      const cs = getComputedStyle(p);
      if (/auto|scroll/.test(cs.overflowX) && p.scrollWidth > p.clientWidth + 1) return p;
      if (/auto|scroll/.test(cs.overflowY) && p.scrollHeight > p.clientHeight + 1) return p;
    }
    return null;
  };
  const clipped = [];
  for (const el of document.querySelectorAll('button, [role="button"], #hud, [data-hud]')) {
    if (!isVisible(el)) continue;
    const box = scrollParent(el) || el;
    if (overflows(box.getBoundingClientRect())) {
      clipped.push(el.id || (el.textContent || '').trim().slice(0, 60) || el.tagName.toLowerCase());
    }
  }
  return clipped;
}

/** Game surface detection. Runs inside the page. */
function detectGame() {
  const hasCanvas = (root) => {
    if (root.querySelector('canvas')) return true;
    for (const el of root.querySelectorAll('*')) {
      if (el.shadowRoot && hasCanvas(el.shadowRoot)) return true;
    }
    return false;
  };
  return {
    canvas: hasCanvas(document),
    diagnostics: Boolean(window.__GAME_DIAGNOSTICS__),
    qaHook: Boolean(window.__MAGA_QA__ || window.__OPENGAME_QA__),
    href: location.href,
  };
}

/** Loop counters at one moment. Runs inside the page. */
function readLiveness() {
  const sources = [window.__GAME_DIAGNOSTICS__, window.__MAGA_QA__, window.__OPENGAME_QA__];
  const firstNumber = (pick) => {
    for (const source of sources) {
      const value = source ? pick(source) : undefined;
      if (typeof value === 'number' && Number.isFinite(value)) return value;
    }
    return null;
  };
  const status = sources.map((s) => s?.status).find((s) => typeof s === 'string');
  return {
    rafFrames: window.__OPENGAME_PROBE__?.frames ?? 0,
    offscreenCanvas: Boolean(window.__OPENGAME_PROBE__?.offscreenCanvas),
    fixedTicks: firstNumber((s) => s.fixedTicks),
    drawCalls: firstNumber((s) => s.render?.drawCalls),
    status: status ?? null,
    paused: sources.some((s) => s?.paused === true),
  };
}

/** Call the first QA function that exists. Runs inside the page. */
function callGameHook(names) {
  for (const source of [window.__MAGA_QA__, window.__OPENGAME_QA__, window.__GAME_DIAGNOSTICS__]) {
    for (const name of names) {
      if (typeof source?.[name] !== 'function') continue;
      try {
        const result = source[name]();
        if (typeof result?.catch === 'function') result.catch((err) => console.error(err));
        return { called: name, error: null };
      } catch (err) {
        return { called: name, error: String(err?.message || err) };
      }
    }
  }
  return { called: null, error: null };
}

/** Center of the visible start button, or null. Runs inside the page. */
function findStartButton() {
  const isVisible = (el) => {
    if (el.disabled || !el.checkVisibility({ checkOpacity: true, checkVisibilityCSS: true })) return false;
    const r = el.getBoundingClientRect();
    return r.width > 0 && r.height > 0;
  };
  const label = (el) => `${el.textContent || ''} ${el.getAttribute('aria-label') || ''}`.trim();
  let button = null;
  for (const selector of ['[data-testid="start"]', '#btn-start', '#start-btn']) {
    button ??= [...document.querySelectorAll(selector)].find(isVisible) ?? null;
  }
  button ??=
    [...document.querySelectorAll('button, [role="button"]')].find(
      (el) => isVisible(el) && /start|play|시작|출발|출근|도전/i.test(label(el)),
    ) ?? null;
  if (!button) return null;
  button.scrollIntoView({ block: 'nearest', inline: 'nearest' });
  const r = button.getBoundingClientRect();
  return { x: r.left + r.width / 2, y: r.top + r.height / 2, label: button.id || label(button).slice(0, 60) };
}

/**
 * Hide everything except visible canvases and return the largest one's box in page coordinates.
 * Constructed style sheets also reach canvases in shadow roots and are not blocked by a page's CSP.
 * Runs inside the page.
 */
function isolateCanvas() {
  const roots = [];
  const collect = (root) => {
    roots.push(root);
    for (const el of root.querySelectorAll('*')) if (el.shadowRoot) collect(el.shadowRoot);
  };
  collect(document);
  let best = null;
  const marked = [];
  for (const canvas of roots.flatMap((root) => [...root.querySelectorAll('canvas')])) {
    if (!canvas.checkVisibility({ checkOpacity: true, checkVisibilityCSS: true })) continue;
    const r = canvas.getBoundingClientRect();
    const left = Math.max(0, r.left);
    const top = Math.max(0, r.top);
    const width = Math.min(innerWidth, r.right) - left;
    const height = Math.min(innerHeight, r.bottom) - top;
    if (width < 32 || height < 32) continue;
    canvas.setAttribute('data-maga-probe-canvas', '');
    marked.push(canvas);
    if (!best || width * height > best.width * best.height) {
      best = { x: left + scrollX, y: top + scrollY, width, height };
    }
  }
  if (!best) return null;
  const sheet = new CSSStyleSheet();
  const strong = ':not(#_maga1):not(#_maga2)';
  sheet.replaceSync(`
    *:not([data-maga-probe-canvas])${strong} { visibility: hidden !important; transition: none !important; }
    html${strong}, body${strong} { background: none !important; }
    canvas[data-maga-probe-canvas]${strong} {
      visibility: visible !important; background: none !important; border-color: transparent !important;
      box-shadow: none !important; outline: none !important; transition: none !important;
    }`);
  for (const root of roots) root.adoptedStyleSheets = [...root.adoptedStyleSheets, sheet];
  window.__MAGA_PROBE_RESTORE__ = () => {
    for (const root of roots) root.adoptedStyleSheets = root.adoptedStyleSheets.filter((s) => s !== sheet);
    for (const canvas of marked) canvas.removeAttribute('data-maga-probe-canvas');
    delete window.__MAGA_PROBE_RESTORE__;
  };
  return best;
}

// Statuses in which a game waits for the player, so the probe has to start it first
const WAITING_STATUSES = new Set([
  'ready', 'title', 'menu', 'idle', 'waiting', 'start', 'intro', 'attract', 'lobby', 'paused', 'boot', 'loading',
]);
const LOADING_STATUSES = new Set(['boot', 'loading']);
const ENDED_STATUS = /over|dead|fail|lost|lose|won|clear|finish|ended|timeout/;
const KEYS = {
  Space: { key: ' ', code: 'Space', windowsVirtualKeyCode: 32, text: ' ' },
  Enter: { key: 'Enter', code: 'Enter', windowsVirtualKeyCode: 13, text: '\r' },
  ArrowRight: { key: 'ArrowRight', code: 'ArrowRight', windowsVirtualKeyCode: 39 },
  KeyD: { key: 'd', code: 'KeyD', windowsVirtualKeyCode: 68, text: 'd' },
};
const GAMEPLAY_KEYS = ['Space', 'ArrowRight', 'KeyD'];
const KEY_HOLD_MS = 350;
const AFTER_INPUT_MS = 450;
const SLOW_RENDERER_WAIT_MS = 3000;

/** Growth of a counter that may restart from zero when a run begins. Null when the game does not report it. */
function counterDelta(from, to) {
  if (from === null || to === null) return null;
  return to >= from ? to - from : to;
}

/** Start the game, send real input and measure whether it runs. gameplayEvidence() runs before the retry test. */
async function runPlayLoop({ page, evalJson, game, hashCanvas, gameplayEvidence }) {
  const read = () => evalJson(`(${readLiveness})()`);
  const callHook = (names) => evalJson(`(${callGameHook})(${JSON.stringify(names)})`);
  const statusOf = (s) => String(s.status ?? '').trim().toLowerCase();
  const isWaiting = (s) => WAITING_STATUSES.has(statusOf(s));
  const waitUntil = async (done, timeoutMs) => {
    const deadline = Date.now() + timeoutMs;
    let now = await read();
    while (!done(now) && Date.now() < deadline) {
      await sleep(100);
      now = await read();
    }
    return now;
  };
  const key = (name, type) => page.send('Input.dispatchKeyEvent', { type, ...KEYS[name] });
  const tapKey = async (name) => {
    await key(name, 'keyDown');
    await sleep(60);
    await key(name, 'keyUp');
  };
  const clickStart = async () => {
    const button = await evalJson(`(${findStartButton})()`);
    if (!button) return false;
    const at = { x: button.x, y: button.y, button: 'left', clickCount: 1 };
    await page.send('Input.dispatchMouseEvent', { type: 'mouseMoved', x: button.x, y: button.y });
    await page.send('Input.dispatchMouseEvent', { type: 'mousePressed', ...at });
    await page.send('Input.dispatchMouseEvent', { type: 'mouseReleased', ...at });
    return true;
  };

  // Some games pause without window focus, which a headless page does not have
  await page.send('Emulation.setFocusEmulationEnabled', { enabled: true }).catch(() => {});
  const hookErrors = [];
  const useHook = async (names) => {
    const { called, error } = await callHook(names);
    if (error) hookErrors.push(`${called}(): ${error}`);
    return called;
  };

  // 1. Start
  let initial = await read();
  if (LOADING_STATUSES.has(statusOf(initial))) initial = await waitUntil((s) => !LOADING_STATUSES.has(statusOf(s)), 5000);
  const reportsStatus = initial.status !== null;
  let startMethod = null;
  if (!reportsStatus || isWaiting(initial)) {
    const attempts = [
      ['hook', async () => Boolean(await useHook(['start', 'startGame']))],
      ['click', clickStart],
    ];
    // Without a status there is no way to tell a title screen from play, and the gameplay keys follow anyway
    if (reportsStatus) {
      attempts.push(['Space', async () => (await tapKey('Space'), true)], ['Enter', async () => (await tapKey('Enter'), true)]);
    }
    for (const [method, attempt] of attempts) {
      if (!(await attempt())) continue;
      startMethod = method;
      if (!reportsStatus || !isWaiting(await waitUntil((s) => !isWaiting(s), 1500))) break;
    }
  }

  // 2. Hold real gameplay keys, then let the game run on
  // A focused button would treat Space as another click
  await evalJson("document.activeElement?.matches?.('button, [role=\"button\"]') && document.activeElement.blur()");
  const from = await read();
  const sampleStart = Date.now();
  for (const name of GAMEPLAY_KEYS) await key(name, 'keyDown');
  await sleep(KEY_HOLD_MS);
  for (const name of GAMEPLAY_KEYS) await key(name, 'keyUp');
  await sleep(AFTER_INPUT_MS);
  const moved = (base) => (s) => (counterDelta(base.fixedTicks, s.fixedTicks) ?? counterDelta(base.rafFrames, s.rafFrames)) > 0;
  const after = await waitUntil(moved(from), SLOW_RENDERER_WAIT_MS);
  const ticksDelta = counterDelta(from.fixedTicks, after.fixedTicks);
  const rafDelta = counterDelta(from.rafFrames, after.rafFrames);
  // A worker's frames cannot be counted here. Without fixedTicks, only changing canvas pixels show that it runs.
  let offscreenCanvasChanged = null;
  if (after.offscreenCanvas && ticksDelta === null && !(rafDelta > 0)) {
    offscreenCanvasChanged = false;
    let previous = await hashCanvas();
    for (let i = 0; i < 4 && previous && !offscreenCanvasChanged; i += 1) {
      for (const name of GAMEPLAY_KEYS) await key(name, i % 2 ? 'keyUp' : 'keyDown');
      await sleep(KEY_HOLD_MS);
      const current = await hashCanvas();
      offscreenCanvasChanged = current !== null && current !== previous;
      previous = current;
    }
    for (const name of GAMEPLAY_KEYS) await key(name, 'keyUp');
  }
  const result = {
    started: reportsStatus ? !isWaiting(after) || !isWaiting(from) : moved(from)(after) || offscreenCanvasChanged === true,
    startMethod,
    inputSent: true,
    inputs: GAMEPLAY_KEYS,
    qaHook: game.qaHook || game.diagnostics,
    ticksDelta,
    rafDelta,
    sampleMs: Date.now() - sampleStart,
    offscreenCanvas: after.offscreenCanvas,
    offscreenCanvasChanged,
    retryTested: false,
    retryOk: null,
    pauseTested: false,
    pauseOk: null,
    statusBefore: initial.status,
    statusAfter: after.status,
    hookErrors,
  };
  await gameplayEvidence();

  // 3. Retry must bring the game back to a running or waiting state. Without a retry hook, try pause and resume.
  const isReset = (base) => (s) =>
    !ENDED_STATUS.test(statusOf(s)) && (isWaiting(s) || s.fixedTicks === null || moved(base)(s));
  const beforeRetry = await read();
  const errorsBefore = hookErrors.length;
  if (await useHook(['retry', 'triggerRetry', 'restart'])) {
    const retried = await waitUntil(isReset(beforeRetry), SLOW_RENDERER_WAIT_MS);
    result.retryTested = true;
    result.retryOk = hookErrors.length === errorsBefore && isReset(beforeRetry)(retried);
  } else if (beforeRetry.fixedTicks !== null && (await useHook(['pause']))) {
    await sleep(150);
    const paused = await read();
    await sleep(400);
    const stillPaused = await read();
    const resumed = await useHook(['resume']);
    const running = await waitUntil(moved(stillPaused), SLOW_RENDERER_WAIT_MS);
    result.pauseTested = true;
    result.pauseOk = Boolean(resumed) && stillPaused.fixedTicks === paused.fixedTicks && moved(stillPaused)(running);
  }
  return result;
}

async function probe(opts) {
  let target;
  try {
    target = new URL(opts.url);
  } catch {
    throw new ProbeFailure('INVALID_URL', `Not a valid URL: ${opts.url}`);
  }
  if (target.protocol !== 'http:' && target.protocol !== 'https:') {
    throw new ProbeFailure('INVALID_URL', `Only http(s) game URLs can be verified, got ${target.protocol}`);
  }

  const wsUrl = await launchChrome(opts.browser, opts.userDataDir);
  const consoleErrors = [];
  const pageExceptions = [];

  // Discover page target via HTTP /json/list on the same DevTools port
  const port = new URL(wsUrl).port;
  const targets = await (await fetch(`http://127.0.0.1:${port}/json/list`)).json();
  const pageTarget = targets.find((t) => t.type === 'page' && t.webSocketDebuggerUrl);
  if (!pageTarget) throw new ProbeFailure('BROWSER_LAUNCH_FAILED', 'Browser exposed no page target.');

  const page = await openWs(pageTarget.webSocketDebuggerUrl);

  page.on('Runtime.exceptionThrown', (params) => {
    const ex = params.exceptionDetails || {};
    pageExceptions.push(ex.exception?.description || ex.text || 'Uncaught exception');
  });
  page.on('Runtime.consoleAPICalled', (params) => {
    if (params.type === 'error') {
      const txt = (params.args || []).map((a) => a.value ?? a.description ?? '').join(' ');
      consoleErrors.push(txt || 'console.error');
    }
  });
  page.on('Log.entryAdded', (params) => {
    if (params.entry?.level === 'error') {
      consoleErrors.push([params.entry.text || 'log.error', params.entry.url].filter(Boolean).join(' '));
    }
  });
  const documentResponses = [];
  page.on('Network.responseReceived', (params) => {
    if (params.type === 'Document') documentResponses.push({ frameId: params.frameId, ...params.response });
  });
  let markLoaded;
  const loaded = new Promise((resolve) => {
    markLoaded = resolve;
  });

  await page.send('Page.enable');
  await page.send('Runtime.enable');
  await page.send('Log.enable');
  await page.send('Network.enable');

  // Inject WebGPU uncaptured-error capture hook before any page script executes
  await page.send('Page.addScriptToEvaluateOnNewDocument', {
    source: `(() => {
      // Count frames in which the page's own requestAnimationFrame callbacks run
      const probe = { frames: 0, lastTimestamp: -1, offscreenCanvas: false };
      window.__OPENGAME_PROBE__ = probe;
      const nativeRaf = window.requestAnimationFrame.bind(window);
      window.requestAnimationFrame = (callback) => {
        if (typeof callback !== 'function') return nativeRaf(callback);
        return nativeRaf((timestamp) => {
          if (timestamp !== probe.lastTimestamp) {
            probe.lastTimestamp = timestamp;
            probe.frames += 1;
          }
          callback(timestamp);
        });
      };
      // A worker-rendered canvas has its loop outside this page, where it cannot be counted
      const transfer = HTMLCanvasElement.prototype.transferControlToOffscreen;
      if (transfer) {
        HTMLCanvasElement.prototype.transferControlToOffscreen = function() {
          probe.offscreenCanvas = true;
          return transfer.call(this);
        };
      }

      window.__OPENGAME_WEBGPU_ERRORS__ = [];
      if (typeof GPUAdapter !== 'undefined' && GPUAdapter.prototype && GPUAdapter.prototype.requestDevice) {
        const orig = GPUAdapter.prototype.requestDevice;
        GPUAdapter.prototype.requestDevice = async function(...args) {
          const dev = await orig.apply(this, args);
          try {
            dev.addEventListener('uncapturederror', (ev) => {
              window.__OPENGAME_WEBGPU_ERRORS__.push(String(ev.error?.message || ev.error || 'webgpu_uncaptured_error'));
            });
          } catch {}
          return dev;
        };
      }
    })();`,
  });

  const evalJson = async (expr) => {
    const res = await page.send('Runtime.evaluate', { expression: expr, returnByValue: true, awaitPromise: true });
    if (res?.exceptionDetails) {
      const ex = res.exceptionDetails;
      throw new ProbeFailure('PROBE_EVAL_FAILED', ex.exception?.description || ex.text || 'evaluate failed');
    }
    return res?.result?.value;
  };

  const setViewport = (width, height, mobile) =>
    page.send('Emulation.setDeviceMetricsOverride', { width, height, deviceScaleFactor: 1, mobile });

  const auditViewport = async () => {
    // Layout viewport size: window.innerWidth grows with overflowing content under mobile emulation
    const { cssLayoutViewport } = await page.send('Page.getLayoutMetrics');
    const vw = cssLayoutViewport.clientWidth;
    const vh = cssLayoutViewport.clientHeight;
    return { vw, vh, clipped: await evalJson(`(${auditClipping})(${vw}, ${vh})`) };
  };

  const screenshot = async (clip = undefined) => {
    const shot = await page.send('Page.captureScreenshot', { format: 'png', ...(clip ? { clip: { ...clip, scale: 1 } } : {}) });
    return Buffer.from(shot.data, 'base64');
  };

  const capture = async (name, clip = undefined) => {
    const buf = await screenshot(clip);
    fs.writeFileSync(path.join(opts.captureDir, name), buf);
    return sha256Buffer(buf);
  };

  /** Run use(rect) while only the canvas is visible. Returns null when the page shows no canvas. */
  const withIsolatedCanvas = async (use) => {
    const rect = await evalJson(`(${isolateCanvas})()`);
    if (!rect) return null;
    try {
      await sleep(120);
      return await use(rect);
    } finally {
      await evalJson('window.__MAGA_PROBE_RESTORE__?.()');
    }
  };

  await setViewport(1440, 900, false);
  page.on('Page.loadEventFired', () => markLoaded());
  const nav = await page.send('Page.navigate', { url: opts.url });
  if (nav.errorText) {
    throw new ProbeFailure('NAVIGATION_FAILED', `${opts.url} could not be loaded: ${nav.errorText}`);
  }
  await Promise.race([loaded, sleep(8000)]);

  // Main-document HTTP status (last entry covers redirects and client-side navigations)
  const mainDoc = documentResponses.filter((r) => r.frameId === nav.frameId).at(-1);
  if (!mainDoc) {
    throw new ProbeFailure('NAVIGATION_FAILED', `${opts.url} returned no HTTP document response.`);
  }
  const httpStatus = mainDoc.status;
  if (httpStatus < 200 || httpStatus > 299) {
    throw new ProbeFailure('HTTP_STATUS', `${mainDoc.url} returned HTTP ${httpStatus}.`);
  }

  // Engines may create their canvas after async WASM/WebGPU init
  let game = await evalJson(`(${detectGame})()`);
  for (let i = 0; i < 24 && !(game.canvas || game.diagnostics || game.qaHook); i += 1) {
    await sleep(250);
    game = await evalJson(`(${detectGame})()`);
  }
  if (!/^https?:/.test(game.href)) {
    throw new ProbeFailure('NAVIGATION_FAILED', `Page navigated away to ${game.href}.`);
  }
  if (!(game.canvas || game.diagnostics || game.qaHook)) {
    const failure = new ProbeFailure(
      'NO_GAME_DETECTED',
      'Page has no <canvas> and exposes none of window.__GAME_DIAGNOSTICS__, window.__MAGA_QA__ and window.__OPENGAME_QA__.',
    );
    failure.details = { httpStatus, consoleErrors, pageExceptions };
    throw failure;
  }
  await sleep(950);

  // Is the game running? Slow software renderers get up to 3s to show 3 frames.
  const before = await evalJson(`(${readLiveness})()`);
  const sampleStart = Date.now();
  let after;
  do {
    await sleep(300);
    after = await evalJson(`(${readLiveness})()`);
  } while (after.rafFrames - before.rafFrames < 3 && Date.now() - sampleStart < 3000);
  const hasTicks = before.fixedTicks !== null && after.fixedTicks !== null;
  const liveness = {
    sampleMs: Date.now() - sampleStart,
    rafFrames: after.rafFrames - before.rafFrames,
    ticksDelta: hasTicks ? after.fixedTicks - before.fixedTicks : null,
    drawCalls: after.drawCalls === null ? before.drawCalls : Math.max(before.drawCalls ?? 0, after.drawCalls),
    status: after.status,
    paused: after.paused,
    offscreenCanvas: after.offscreenCanvas,
  };

  // 1. Desktop 1440x900 audit & PNG capture
  const desktop = await auditViewport();
  const info = await evalJson(`(() => {
    // Detect WebGL renderer (SwiftShader vs hardware)
    let rendererString = '';
    try {
      const tmp = document.createElement('canvas');
      const gl = tmp.getContext('webgl2') || tmp.getContext('webgl');
      if (gl) {
        const ext = gl.getExtension('WEBGL_debug_renderer_info');
        rendererString = ext ? String(gl.getParameter(ext.UNMASKED_RENDERER_WEBGL)) : String(gl.getParameter(gl.RENDERER));
      }
    } catch {}
    const d = window.__GAME_DIAGNOSTICS__ || null;
    return {
      rendererString,
      diagnostics: d ? {
        profile: d.profile,
        backend: d.backend,
        status: d.status,
        fps: d.fps,
        rescueCount: d.rescueCount,
        assetsLoaded: d.assetsLoaded,
        drawCalls: d.render?.drawCalls,
        triangles: d.render?.triangles,
      } : null,
    };
  })()`);
  const desktopSha = await capture('desktop-1440.png');

  // 2. Mobile 390x844 audit & PNG capture
  await setViewport(390, 844, true);
  await sleep(350);
  const mobile = await auditViewport();
  const mobileSha = await capture('mobile-390.png');

  // 3. Play loop on the desktop viewport, with captures of the running game and of its canvas alone
  await setViewport(1440, 900, false);
  await sleep(350);
  const captures = {
    'qa/captures/desktop-1440.png': desktopSha,
    'qa/captures/mobile-390.png': mobileSha,
  };
  let canvasRect = null;
  const playLoop = await runPlayLoop({
    page,
    evalJson,
    game,
    hashCanvas: () => withIsolatedCanvas(async (rect) => sha256Buffer(await screenshot(rect))),
    gameplayEvidence: async () => {
      captures['qa/captures/gameplay-1440.png'] = await capture('gameplay-1440.png');
      await withIsolatedCanvas(async (rect) => {
        canvasRect = rect;
        captures['qa/captures/canvas-1440.png'] = await capture('canvas-1440.png', rect);
      });
    },
  });

  const webgpuErrors = (await evalJson('window.__OPENGAME_WEBGPU_ERRORS__ || []')) || [];
  const isSoftware = /swiftshader|llvmpipe|software|basic render/i.test(info.rendererString);

  return {
    ok: true,
    status: 'OK',
    url: opts.url,
    httpStatus,
    gameDetected: { canvas: game.canvas, diagnostics: game.diagnostics, qaHook: game.qaHook },
    rendererString: info.rendererString,
    rendererType: !info.rendererString ? 'unknown' : isSoftware ? 'software' : 'hardware',
    frameTimeGateExempt: isSoftware,
    hudClipped: desktop.clipped.length > 0 || mobile.clipped.length > 0,
    desktop,
    mobile,
    consoleErrors,
    pageExceptions,
    webgpuErrors,
    diagnostics: info.diagnostics,
    liveness,
    playLoop,
    canvasRect,
    hasQaHook: game.qaHook,
    captures,
  };
}

function failureResult(opts, err) {
  return {
    ok: false,
    status: 'FAIL',
    reason: err?.reason || 'PROBE_ERROR',
    message: String(err?.message || err),
    url: opts.url,
    ...(err?.details || {}),
  };
}

async function main() {
  const opts = parseArgs(process.argv.slice(2));
  if (!opts.browser || !opts.url || !opts.captureDir) {
    console.error('Usage: cdp_probe.mjs --browser <path> --url <url> --capture-dir <dir>');
    process.exit(2);
  }
  if (typeof WebSocket === 'undefined' || typeof fetch === 'undefined') {
    await emitAndExit(
      { ok: false, status: 'NOT_RUN', reason: 'NODE_WEBSOCKET_UNAVAILABLE', message: 'Node.js 22+ is required.' },
      3,
    );
  }

  let watchdog;
  const deadline = new Promise((_, reject) => {
    watchdog = setTimeout(
      () => reject(new ProbeFailure('PROBE_TIMEOUT', `Probe exceeded ${opts.timeoutMs}ms.`)),
      opts.timeoutMs,
    );
  });
  try {
    fs.mkdirSync(opts.captureDir, { recursive: true });
    const result = await Promise.race([probe(opts), deadline]);
    await emitAndExit(result, 0);
  } catch (err) {
    await emitAndExit(failureResult(opts, err), 1);
  } finally {
    clearTimeout(watchdog);
    await cleanup();
  }
}

main().catch(async (err) => {
  await cleanup();
  console.error(String(err?.stack || err));
  process.exit(1);
});
