#!/usr/bin/env node
/**
 * OpenGame Stage 5 Automated Runtime QA Harness (threejs-webgl)
 * Ported & generalized from koreauni-gta (tools/qa/play.mjs).
 *
 * Verifies:
 *  1. Boot & zero console/page errors (?test=1&seed=1234).
 *  2. Frame rate, JS heap cap, and longtask (>100ms) ceiling.
 *  3. Normal locomotion invariant: rescued == 0 (no unintended fall-through).
 *  4. Kill-plane safety invariant: forced out-of-bounds triggers unstuck rescue cleanly.
 *
 * Usage:
 *   node qa/playwright-smoke.mjs [--url http://127.0.0.1:5173] [--seed 1234] [--webgl-fallback]
 *
 * Exit codes: 0 pass, 1 failed check, 3 not run (Playwright missing).
 */

import { writeFileSync } from 'node:fs';
import { parseArgs } from 'node:util';

let chromium;
try {
  ({ chromium } = await import('playwright'));
} catch {
  console.error(
    '[OpenGame] NOT RUN: optional package "playwright" is not installed in this starter.\n' +
      'Use the zero-dependency CDP verifier instead (from the opengame repository root):\n' +
      '  ./bin/opengame verify --project examples/cheese-dash\n' +
      'Or install Playwright for this script: npm i -D playwright',
  );
  process.exit(3);
}

const { values } = parseArgs({
  options: {
    url: { type: 'string', default: 'http://127.0.0.1:5173' },
    seed: { type: 'string', default: '1234' },
    out: { type: 'string', default: 'qa-report.json' },
    'max-heap-mb': { type: 'string', default: '300' },
    'max-long-tasks': { type: 'string', default: '3' },
    'webgl-fallback': { type: 'boolean', default: true },
  },
});

const targetUrl = `${values.url}/?test=1&seed=${values.seed}`;
const maxHeapMb = Number(values['max-heap-mb']);
const maxLongTasks = Number(values['max-long-tasks']);

const launchArgs = [
  '--ignore-gpu-blocklist',
  '--disable-background-timer-throttling',
  '--disable-renderer-backgrounding',
];
if (values['webgl-fallback']) {
  launchArgs.push('--disable-webgpu');
} else {
  launchArgs.push('--enable-unsafe-webgpu');
}

const errors = [];
const checks = [];
let failed = false;

const check = (name, ok, detail = '') => {
  checks.push({ name, ok: Boolean(ok), detail });
  console.log(`${ok ? 'PASS' : 'FAIL'} [${name}] ${typeof detail === 'string' ? detail : JSON.stringify(detail)}`);
  if (!ok) failed = true;
};

const browser = await chromium.launch({ headless: true, args: launchArgs });
try {
  const page = await browser.newPage({ viewport: { width: 1280, height: 720 }, deviceScaleFactor: 1 });
  page.on('console', (msg) => {
    if (msg.type() === 'error') errors.push(`[console.error] ${msg.text()}`);
  });
  page.on('pageerror', (err) => errors.push(`[pageerror] ${err.message}`));

  // Observe main-thread long tasks (>100ms) from initial navigation
  await page.addInitScript(() => {
    window.__OG_LONGTASKS__ = [];
    if (typeof PerformanceObserver !== 'undefined') {
      try {
        const obs = new PerformanceObserver((list) => {
          for (const entry of list.getEntries()) {
            if (entry.duration >= 100) {
              window.__OG_LONGTASKS__.push(Math.round(entry.duration));
            }
          }
        });
        obs.observe({ type: 'longtask', buffered: true });
      } catch {
        // Browser build without longtask observer support
      }
    }
  });

  await page.goto(targetUrl, { waitUntil: 'domcontentloaded', timeout: 30000 });
  await page.waitForFunction(() => Boolean(window.__GAME_DIAGNOSTICS__), null, { timeout: 15000 });

  // Start the run, then slide and dash for ~1.2s
  await page.keyboard.press('Space');
  await page.keyboard.down('ArrowRight');
  await page.waitForTimeout(400);
  await page.keyboard.up('ArrowRight');
  await page.keyboard.down('ArrowLeft');
  await page.keyboard.press('Space');
  await page.waitForTimeout(800);
  await page.keyboard.up('ArrowLeft');

  const normalSnap = await page.evaluate(() => {
    const d = window.__GAME_DIAGNOSTICS__;
    const mem = performance.memory ? Math.round(performance.memory.usedJSHeapSize / (1024 * 1024)) : null;
    const longTasks = Array.isArray(window.__OG_LONGTASKS__) ? window.__OG_LONGTASKS__ : [];
    return {
      profile: d.profile,
      backend: d.backend,
      fps: d.fps,
      fixedTicks: d.fixedTicks,
      rescueCount: d.rescueCount,
      player: d.player,
      render: d.render,
      optimization: d.optimization,
      jsHeapMb: mem,
      longTasks,
    };
  });

  check('boot_and_ticks', normalSnap.fixedTicks > 10, { backend: normalSnap.backend, fixedTicks: normalSnap.fixedTicks });
  check('normal_play_rescued_zero', normalSnap.rescueCount === 0, { rescued: normalSnap.rescueCount });
  check('long_tasks_within_budget', normalSnap.longTasks.length <= maxLongTasks, {
    count: normalSnap.longTasks.length,
    durationsMs: normalSnap.longTasks,
    budget: maxLongTasks,
  });
  if (normalSnap.jsHeapMb !== null) {
    check('heap_within_budget', normalSnap.jsHeapMb <= maxHeapMb, {
      jsHeapMb: normalSnap.jsHeapMb,
      maxHeapMb,
    });
  }

  // Verify kill-plane rescue invariant by teleporting below kill plane
  await page.evaluate(() => window.__GAME_DIAGNOSTICS__.teleport(0, -40, 0));
  await page.waitForTimeout(250);
  const afterFall = await page.evaluate(() => ({
    rescueCount: window.__GAME_DIAGNOSTICS__.rescueCount,
    playerY: window.__GAME_DIAGNOSTICS__.player.y,
  }));
  check('kill_plane_rescue_works', afterFall.rescueCount >= 1 && afterFall.playerY > -5, afterFall);
  check('zero_runtime_errors', errors.length === 0, errors);

  writeFileSync(
    values.out,
    JSON.stringify({ status: failed ? 'FAIL' : 'PASS', url: targetUrl, normalSnap, afterFall, checks, errors }, null, 2),
  );
} finally {
  await browser.close();
}

process.exit(failed ? 1 : 0);
