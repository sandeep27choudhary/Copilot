#!/usr/bin/env node
/* Render a scene file to video, or to still sheets for review.
 *   node render.cjs scene.js out.mp4                 final (motion blur, sound)
 *   node render.cjs scene.js out.mp4 --draft         half size, 30 fps, no blur: check timing fast
 *   node render.cjs scene.js sheet.jpg --sheet 24    storyboard of 24 evenly spaced frames
 *   node render.cjs scene.js strip.jpg --strip 2.4,2.8,12   12 frames across one action
 *   node render.cjs scene.js still.jpg --at 3.2      one full-quality frame
 *   node render.cjs scene.js new.mp4 --reuse old.mp4   new sound on an already rendered picture, in seconds
 * Options: --from s --to s --fps n --samples n --scale x --workers n --vo voice.mp3 --no-audio --crf n */
const fs = require('fs'), path = require('path'), os = require('os'), { spawn, spawnSync, execSync } = require('child_process');
const { synth } = require('./sound.cjs');
const argv = process.argv.slice(2), pos = [], opt = {}, flags = new Set(['draft', 'no-audio']);
for (let i = 0; i < argv.length; i++) { if (argv[i].startsWith('--')) { const k = argv[i].slice(2); opt[k] = flags.has(k) ? true : argv[++i]; } else pos.push(argv[i]); }
const [sceneFile, out] = pos; if (!sceneFile || !out) { console.error('usage: render.cjs scene.js out.(mp4|jpg) [options]'); process.exit(1); }
function playwright() { try { return require('playwright'); } catch {} try { return require(path.join(execSync('npm root -g').toString().trim(), 'playwright')); } catch {}
  console.error('Playwright not found. Run: npm i -g playwright && npx playwright install chromium'); process.exit(1); }
/* `//@include file.js` lines pull in shared characters and props, relative to the including file. */
function sources(f, seen = new Set()) { f = path.resolve(f); if (seen.has(f)) return []; seen.add(f); const s = fs.readFileSync(f, 'utf8'); const inc = [...s.matchAll(/^\/\/@include\s+(\S+)/gm)].flatMap((m) => sources(path.join(path.dirname(f), m[1]), seen)); return [...inc, f]; }
(async () => {
  const browser = await playwright().chromium.launch({ args: ['--no-sandbox'] }); const files = [path.join(__dirname, 'kit.js'), ...sources(sceneFile)];
  const open = async (scale) => { const p = await browser.newPage(); let bad = null; p.on('pageerror', (e) => { bad = e; }); p.on('console', (m) => console.log('[scene]', m.text())); await p.setContent('<!doctype html><body>');
    for (const f of files) await p.addScriptTag({ path: f }); if (bad) throw bad; if (!(await p.evaluate(() => !!window.__scene))) throw new Error('scene never called defineScene()'); await p.evaluate((s) => window.__setup(s), scale); return p; };
  const still = opt.sheet || opt.strip || opt.at; const scale = +(opt.scale || (opt.at ? 1 : still ? 0.3 : opt.draft ? 0.5 : 1)); const first = await open(scale);
  const S = await first.evaluate(() => { const s = window.__scene; return { width: s.width, height: s.height, fps: s.fps, duration: s.duration, cues: s.cues }; });
  const fps = +(opt.fps || (opt.draft ? 30 : S.fps)); const samples = opt.samples ? +opt.samples : opt.draft ? 1 : undefined;
  let times; if (opt.at) times = [+opt.at]; else if (opt.sheet) times = Array.from({ length: +opt.sheet }, (_, i) => ((i + 0.5) / +opt.sheet) * S.duration);
  else if (opt.strip) { const [a, b, n = 10] = opt.strip.split(',').map(Number); times = Array.from({ length: n }, (_, i) => a + ((b - a) * i) / (n - 1)); }
  const f0 = Math.round(+(opt.from || 0) * fps), f1 = Math.round(+(opt.to || S.duration) * fps); const jobs = opt.reuse ? [] : times ? times.map((t) => t * fps) : Array.from({ length: f1 - f0 }, (_, i) => f0 + i);
  const W = Math.min(jobs.length || 1, +(opt.workers || Math.max(1, os.cpus().length))); const pages = [first, ...(await Promise.all(Array.from({ length: W - 1 }, () => open(scale))))];
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'anim-')); const done = new Map(); let next = 0, write = 0; const t0 = Date.now();
  let ff = null, ffDone; const video = opt.reuse ? path.resolve(opt.reuse) : path.join(tmp, 'v.mp4'); if (!times && !opt.reuse) { ff = spawn('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'image2pipe', '-c:v', 'mjpeg', '-framerate', String(fps), '-i', '-', '-vf', 'scale=trunc(iw/2)*2:trunc(ih/2)*2:out_color_matrix=bt709:out_range=tv,format=yuv420p', '-c:v', 'libx264', '-preset', opt.draft ? 'veryfast' : 'medium', '-crf', String(opt.crf || (opt.draft ? 24 : 18)), '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-movflags', '+faststart', video], { stdio: ['pipe', 'inherit', 'inherit'] }); ffDone = new Promise((r) => ff.on('close', r)); }
  const flush = async () => { while (done.has(write)) { const b = done.get(write); done.delete(write); if (ff) { if (!ff.stdin.write(b)) await new Promise((r) => ff.stdin.once('drain', r)); } else fs.writeFileSync(path.join(tmp, String(write).padStart(4, '0') + '.jpg'), b); write++; if (ff && write % 120 === 0) console.log(`${write}/${jobs.length} frames, ${((Date.now() - t0) / 1000).toFixed(0)}s`); } };
  let lock = Promise.resolve(); await Promise.all(pages.map(async (p) => { while (next < jobs.length) { const k = next++; const b64 = await p.evaluate(([i, o]) => window.__frame(i, o), [jobs[k], { samples, fps }]); done.set(k, Buffer.from(b64, 'base64')); lock = lock.then(flush); await lock; } }));
  await lock; await browser.close(); fs.mkdirSync(path.dirname(path.resolve(out)), { recursive: true }); const run = (a) => { const r = spawnSync('ffmpeg', ['-y', '-loglevel', 'error', ...a], { stdio: 'inherit' }); if (r.status) process.exit(r.status); };
  if (times) { if (times.length === 1) fs.copyFileSync(path.join(tmp, '0000.jpg'), out); else { const cols = Math.min(times.length, S.width > S.height ? 4 : 8), rows = Math.ceil(times.length / cols); fs.writeFileSync(path.join(tmp, 'l.txt'), ''); run(['-framerate', '1', '-i', path.join(tmp, '%04d.jpg'), '-vf', `tile=${cols}x${rows}:padding=6:color=white`, '-frames:v', '1', '-q:v', '3', out]); }
    console.log(`${out}\n` + times.map((t, i) => `#${i + 1}=${t.toFixed(2)}s`).join(' ')); }
  else { if (opt.reuse && path.resolve(out) === video) { console.error('--reuse needs a different output file'); process.exit(1); } if (ff) { ff.stdin.end(); if (await ffDone) process.exit(1); } const dur = (f1 - f0) / fps; const cues = S.cues.map((c) => ({ ...c, t: c.t - f0 / fps })).filter((c) => c.t > -2 && c.t < dur);
    if (opt['no-audio'] || (!cues.length && !opt.vo)) fs.copyFileSync(video, out); else { const wav = path.join(tmp, 'a.wav'); fs.writeFileSync(wav, synth(cues, dur)); const mix = path.join(tmp, 'mix.wav'), aac = path.join(tmp, 'a.m4a'), master = 'aresample=48000,alimiter=limit=0.6:level=false[o]';
      if (opt.vo) run(['-i', wav, '-i', opt.vo, '-filter_complex', `[1:a]aresample=48000,aformat=channel_layouts=stereo,apad,asplit[v][k];[0:a][k]sidechaincompress=threshold=0.03:ratio=6:attack=15:release=250[b];[b][v]amix=inputs=2:duration=first:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=9,${master}`, '-map', '[o]', '-c:a', 'pcm_s16le', mix]);
      else run(['-i', wav, '-filter_complex', `[0:a]loudnorm=I=-14:TP=-1.5:LRA=11,${master}`, '-map', '[o]', '-c:a', 'pcm_s16le', mix]);
      /* AAC can overshoot the limiter on sharp hits, so measure the encoded result and back off until it is clean. */
      let gain = 0, peak; for (let n = 0; n < 4; n++) { run(['-i', mix, '-af', `volume=${gain}dB`, '-c:a', 'aac', '-b:a', '256k', '-ar', '48000', '-t', String(dur), aac]); const m = spawnSync('ffmpeg', ['-hide_banner', '-nostats', '-i', aac, '-af', 'ebur128=peak=true', '-f', 'null', '-']).stderr.toString().match(/Peak:\s+(-?[\d.]+) dBFS/); peak = m ? +m[1] : 0; if (peak <= -1) break; gain -= Math.max(0.5, peak + 1.3); }
      console.log(`sound: true peak ${peak} dB`); run(['-i', video, '-i', aac, '-map', '0:v', '-map', '1:a', '-map_metadata', '-1', '-c', 'copy', '-t', String(dur), '-movflags', '+faststart', out]); }
    console.log(`${out}: ${jobs.length} frames at ${fps} fps in ${((Date.now() - t0) / 1000).toFixed(0)}s`); }
  fs.rmSync(tmp, { recursive: true, force: true });
})().catch((e) => { console.error(e); process.exit(1); });
