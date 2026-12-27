// Run with Node after npm ci in the three sibling starters. Bundle in memory.
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';
import { readFileSync, readdirSync, statSync } from 'node:fs';

const games = ['cheese-dash', 'push-it-cat', 'dont-nod-off'];
const root = new URL('../../', import.meta.url);
const viral = {};
const core = {};

async function load(game, module, lang = 'en') {
  const starter = new URL(game + '/starter/', root);
  const { build } = createRequire(new URL('package.json', starter))('esbuild');
  const src = fileURLToPath(new URL('src/' + module + '.ts', starter));
  const result = await build({ entryPoints: [src], bundle: true, format: 'esm', write: false });
  const url = 'data:text/javascript;base64,' + Buffer.from(result.outputFiles[0].contents).toString('base64');
  globalThis.location = { search: '?lang=' + lang };
  try {
    return await import(url + '#' + lang);
  } finally {
    delete globalThis.location;
  }
}

for (const [index, game] of games.entries()) {
  const { resolveLanguage } = await load(game, 'i18n');
  const denied = () => { throw new Error('storage blocked'); };
  assert.equal(resolveLanguage('?lang=en', () => 'ko', 'ko-KR'), 'en');
  assert.equal(resolveLanguage('?lang=ko', denied, 'en-US'), 'ko');
  assert.equal(resolveLanguage('?lang=bad', () => 'ko', 'en-US'), 'ko');
  assert.equal(resolveLanguage('', () => 'en', 'ko-KR'), 'en');
  assert.equal(resolveLanguage('', denied, 'KO-kr'), 'ko');
  assert.equal(resolveLanguage('', () => null, 'fr-FR'), 'en');
  assert.equal(resolveLanguage('', () => 'bad', 'kok'), 'en');
  const v = viral[game] = await load(game, 'runtime/viralLoop');
  const c = core[game] = await load(game, 'core/' + ['gameCore', 'catGameCore', 'nodGameCore'][index]);
  const base = 'https://example.org/maga/demos/' + game + '/';
  const ghost = '1:3,2:2';
  const url = v.buildShareUrl(base + '?stage=1#ghost=old', 'd', 4, ghost);
  assert.equal(url, base + '?seed=d&stage=4&ghost=1%3A3%2C2%3A2');
  for (const link of [url, base + '?seed=d%26stage%3D4#ghost=1%3A3%2C2%3A2']) {
    const parsed = v.parseShareUrl(link);
    assert.deepEqual(parsed, { seed: 'd', stage: 4, ghost });
    assert.equal(c.createInitialState(parsed.stage, parsed.seed).stageId, 4);
  }
  assert.equal(v.parseShareUrl(v.buildShareUrl(base, 'a&stage=3', 4)).seed, 'a&stage=3');
  for (const invalid of ['0', '3.5', 'NaN', '6']) assert.equal(v.parseShareUrl(base + '?stage=' + invalid).stage, 1);
  for (const raw of ['null', '[1]', '{', 'false', '2', '"oops"', '{"1":{"cleared":true}}']) {
    globalThis.window = { localStorage: { getItem: () => raw } };
    assert.deepEqual(c.loadStageRecords(), {});
  }
  delete globalThis.window;
  console.log(game, url);
}

function play(c, seed, ghost) {
  const s = c.createInitialState(1, seed, ghost);
  s.status = 'playing';
  return s;
}
const cat = core['push-it-cat'];
const nod = core['dont-nod-off'];
const cheese = core['cheese-dash'];
const board = play(cheese, 'progress');
for (const [i, fraction] of [0.31, 0.61, 0.83].entries()) {
  board.distanceM = fraction * board.stage.goalDistanceM;
  const speed = board.boardSpeedMps;
  cheese.stepGame(board, { moveAxis: 0, targetX: null, dashPressed: false });
  assert.equal(board.escalationLevel, i + 1);
  assert(board.boardSpeedMps > speed);
}

const paw = mask => ({ powerBatPressed: !!(mask & 1), pushHeld: !!(mask & 2) });
const lean = mask => ({ pullLeft: !!(mask & 1), pullRight: !!(mask & 2), sipCoffee: !!(mask & 4) });
for (const [game, input, count] of [['push-it-cat', paw, 4], ['dont-nod-off', lean, 8]]) {
  const c = core[game];
  const run = play(c, 'bits');
  const masks = Array.from({ length: count }, (_, i) => i);
  for (const mask of masks) c.stepGame(run, input(mask));
  const decoded = viral[game].decodeGhostInputs(c.getEncodedGhost(run));
  assert.deepEqual(decoded, masks);
  console.log(game, 'masks', decoded.join(','));
}

const original = play(cat, 'replay');
const positions = [];
for (let i = 0; i < 580; i++) {
  cat.stepGame(original, { pushHeld: original.ownerPhase === 'away' && i % 11 < 9, powerBatPressed: i % 47 === 0 });
  positions.push(original.propProgress);
}
assert(original.brokenItems.length > 0);
const replay = play(cat, original.seed, cat.getEncodedGhost(original));
assert.equal(replay.ghostInputs.length, positions.length);
for (const [i, mask] of replay.ghostInputs.entries()) {
  cat.stepGame(replay, paw(mask));
  assert.equal(replay.propProgress, positions[i]);
}
assert.deepEqual(replay.brokenItems, original.brokenItems);
console.log('cat replay', positions.length, 'matching propProgress samples, final', replay.propProgress);

for (const stage of [1, 2]) {
  for (const bat of [false, true]) {
    for (const hold of [true, false]) {
      const outcomes = { cleared: 0, caught: 0, timeout: 0 };
      for (let i = 0; i < 1000; i++) {
        const s = cat.createInitialState(stage, String(i));
        s.status = 'playing';
        for (let t = 0; t < 2800 && s.status === 'playing'; t++) {
          const pushHeld = hold || s.ownerPhase === 'away';
          cat.stepGame(s, { pushHeld, powerBatPressed: bat && pushHeld });
        }
        outcomes[s.status]++;
        if (s.status === 'caught') {
          assert.equal(s.caughtCount, 3);
          assert.equal(s.hearts, 0);
        } else if (s.status === 'cleared' && !hold) {
          assert.equal(s.caughtCount, 0);
          assert.equal(s.hearts, 3);
          assert.equal(s.brokenItems.length, s.stage.queue.length);
          assert(s.director.awayScale < 1 && s.director.warningScale < 1);
        }
      }
      console.log('Stage', stage, hold ? 'nonstop' : 'timed', { bat, ...outcomes });
      assert.deepEqual(outcomes, { cleared: hold ? 0 : 1000, caught: hold ? 1000 : 0, timeout: 0 });
    }
  }
}

const train = play(nod, 'impact');
for (let i = 0; i < 120 && train.status === 'playing'; i++) nod.stepGame(train, lean(1));
assert.equal(train.hitstopSec, 0.085);
assert(train.director.intervalScale < 1 && train.director.impulseScale > 0.85);
for (let i = 0; i < 6; i++) nod.stepGame(train, lean(0));
assert.equal(train.status, 'aftermath');
assert.equal(train.hitstopSec, 0);
for (let i = 6; i < 23; i++) nod.stepGame(train, lean(0));
assert.equal(train.status, 'thunked');
console.log('hitstop 0.085 -> 0 after 6 steps, result on step 23');

const starts = [], ends = [];
const noop = () => {};
class AudioProbe {
  state = 'running';
  currentTime = 0;
  createGain() {
    return { connect: noop, gain: { setValueAtTime: noop, linearRampToValueAtTime: noop, exponentialRampToValueAtTime: noop } };
  }
  createOscillator() {
    return { connect: noop, start: noop, stop: noop, frequency: {
      setValueAtTime: hz => starts.push(hz), exponentialRampToValueAtTime: hz => ends.push(hz),
    } };
  }
}
const fx = await load('dont-nod-off', 'audio/subwaySfx');
globalThis.window = { AudioContext: AudioProbe };
const random = Math.random;
try {
  fx.unlockAudio();
  for (const sample of [0, 0.5, 0.9999]) {
    Math.random = () => sample;
    fx.playRailClack();
  }
} finally {
  Math.random = random;
  delete globalThis.window;
}
assert.equal(starts.length, 6);
assert.equal(new Set(starts.filter((_, i) => !(i % 2))).size, 3);
starts.forEach((hz, i) => {
  const ratio = hz / (i % 2 ? 78 : 92);
  assert(ratio >= 0.95 && ratio <= 1.05);
  assert(Math.abs(ends[i] / (i % 2 ? 44 : 52) - ratio) < 1e-9);
});
console.log('rail clack Hz', starts.filter((_, i) => !(i % 2)));

const read = path => readFileSync(new URL('../' + path, import.meta.url), 'utf8');
const manifest = path => JSON.parse(read(path + '.json'));
const assets = manifest('assets/asset-manifest').assets;
const art = new URL('../starter/public/art/', import.meta.url);
assert.equal(assets.length, 13);
assert.deepEqual(assets.map(a => a.id + a.format).sort(), readdirSync(art).sort());
for (const asset of assets) {
  const file = asset.id + asset.format;
  assert.equal(asset.outputPath, 'starter/public/art/' + file);
  assert(read(asset.usedBy).includes('./art/' + file));
  assert.equal(asset.fileSizeMb, Number((statSync(new URL(file, art)).size / 1048576).toFixed(4)));
}
const visual = manifest('design/visual-spec');
assert.deepEqual(visual.uiHygiene.assetIds, assets.filter(a => a.role === 'ui').map(a => a.id));
const world = manifest('world/world-spec');
const seat = world.spawns[0];
assert.deepEqual([seat.assetId, ...seat.headAssetIds, ...world.props.map(p => p.assetId)].sort(),
  assets.filter(a => a.role !== 'ui').map(a => a.id).sort());
const nodKo = await load('dont-nod-off', 'core/nodGameCore', 'ko');
assert.equal(nod.getStageConfig(4).name, 'Last Train 11:58');
assert.equal(nodKo.getStageConfig(4).routeLabel, '홍대 ▶ 시청');
for (const row of manifest('design/fun-spec').stageLadder) {
  const { id, name, durationSec, failAngleDeg, distanceM } = nodKo.getStageConfig(row.stage);
  const { twist, ...actual } = row;
  assert.deepEqual(actual, { stage: id, name, durationSec, failAngleDeg, distanceM });
}
const media = manifest('media/media-manifest');
assert.deepEqual(media.audio.map(a => a.exportName).sort(), Object.keys(fx).filter(k => k.startsWith('play')).sort());
for (const cue of media.audio) assert(read('starter/src/main.ts').includes(cue.exportName + '('));
console.log('13 art files, 7 scene + 6 UI, 5 stages, 6 procedural cues');
