---
name: master-animator
description: Design and render professional animated video (MP4 with sound) from code, with film-grade motion - real motion blur, spring physics, secondary motion, cinematic camera, synced sound design and an automatic smoothness check. Use this skill whenever the user wants an animation, animated short, YouTube Short, Reel, TikTok, explainer, motion graphic, logo or title animation, kinetic typography, animated character or mascot, intro/outro, or looping video, or asks to make motion smoother, more cinematic or more professional, even if they only say "make a video about X" or paste a script. Also use it for any new Detective Blink case.
compatibility: Node 18+, Playwright with Chromium, ffmpeg
---

# Master Animator

You are the director, the animator and the sound designer. The bundled engine handles smoothness. Your job is the part that makes people stop scrolling: one strong idea, staged clearly, with motion that has weight and intent.

Smoothness alone looks like a screensaver. What reads as "a great animator made this" is **contrast**: stillness before speed, anticipation before action, one part arriving late, one accent colour, silence before the hit. Design contrast on purpose.

## Files

| File | Read it when |
|---|---|
| `references/craft.md` | Before planning motion. Timing numbers, acting, camera, staging, sound. |
| `references/kit.md` | Before writing a scene. The engine API with idioms and traps. |
| `assets/starter.js` | Starting a new scene in a new style. Copy it. |
| `examples/case-001.js` | You want to see a complete 14 s one-shot, or are making a Detective Blink video. |
| `examples/blink-world.js` | Any Detective Blink video. The reusable set: board, light, string, pins, clue cards, stamp, captions, leaps. |
| `examples/detective-blink.character.js` | Reusing Blink, or building any other rig the same way. |

## Workflow

Each stage is cheap to fix and the next one is not, so look at real output before moving on. You cannot judge animation from code.

### 1. Find the one idea
Write one sentence: *"The viewer thinks they are watching ___, then realises ___."* The best ideas are **visual reveals** in which an object already on screen turns out to be something else: the string linking the clues is a giant question mark, and the stamp is its dot. If the sentence describes only a topic ("a video about black holes"), keep going. Reject the first idea that comes to mind, because it is everybody's first idea.

Then fix the look in four decisions, and hold them for the whole video:
- **Material**: what is everything made of? (cut paper, ink, glass, neon tube, clay, chalk, felt)
- **Palette**: a dark, a light, one hero colour, and one accent that appears only where it means something.
- **Light**: where does it come from, and what is the only thing that glows?
- **Rule**: one constraint that makes it recognisable ("no mouths", "everything is one line", "the camera never cuts").

Avoid the default look of generated animation: purple-blue gradients, floating blobs, centred text fading up, everything easing at once, identical cards.

### 2. Beat sheet
List beats with times: action, camera, sound, caption, and the feeling. For vertical shorts:
- **0-0.5 s:** something already moving or strange. No logo, no fade from black.
- **Every 2-3 s:** a change of scale, place or information.
- **About 70-80% through:** the reveal.
- **End:** the last frame matches the first, so it loops.

Put big hits on a beat grid (120 bpm = every 0.5 s). Picture and sound then lock together with no editing.

If the video states facts, check them first, and tell the user what you could not confirm. Read every caption **alone**, as a screenshot would show it: a sentence split across two captions can leave a false claim on screen. Put unknowns as questions.

### 3. Block it
Copy `assets/starter.js` into the user's project and build key poses, the camera path and flat shapes. Then look:
```bash
node <skill>/scripts/render.cjs scene.js sheet.jpg --sheet 24
```
Open the sheet and test every thumbnail: *is it obvious what to look at? does it read in silhouette? is anything important clipped, covered or behind a caption? is a hand or prop crossing the face?* Fix staging now. Polish never rescues bad staging.

### 4. Animate
Add, in this order: anticipation and overshoot on hero actions; arcs; follow-through (`K.follow`) on anything soft or heavy; squash and stretch; blinks and breathing; particles and texture last. Inspect each important action as consecutive frames, the way animators flip drawings:
```bash
node <skill>/scripts/render.cjs scene.js strip.jpg --strip 2.3,3.1,12
```
Check that spacing widens and narrows (even spacing is dead), that the extreme pose is held long enough to read, and that contact frames actually touch.

### 5. Light and finish
View 3 or 4 full-size stills with `--at`. Push the background back (lower contrast, darker edges), put a pool of light on the subject, and keep the accent colour rare. Then add sound cues: most of the perceived quality of an impact is its sound.

### 6. Prove it, then deliver
```bash
node <skill>/scripts/render.cjs scene.js out.mp4        # full quality, slow: about 0.15 s per 1080x1920 frame on 4 cores, so run it in the background
node <skill>/scripts/qa.cjs out.mp4                     # pops, judder, freezes, loop seam
```
Preview timing with `--draft` and re-check a fix with `--from`/`--to` before paying for a full render. Fix every QA issue or be able to say why it is intended (pass real cuts with `--cuts 1.2,3.4`). Look at a strip around the biggest impact in the **final** file: double images there mean a motion started instantly. You cannot hear the result, so say that sound was checked by measurement and not by ear.

If only the sound changed, `--reuse old.mp4` rebuilds it in seconds without re-rendering the picture.

Voiceover: `--vo voice.mp3` mixes it in and ducks the music under it. Time the captions and beats to the recording, not to the script.

## The bar

Before delivering, be honest about these. If one fails, go back.
1. Muted and at thumbnail size, is the story still clear?
2. Is there one moment somebody would replay or describe to a friend?
3. Does every hero move have an anticipation, a fast part and a settle?
4. Does something always live, even in holds?
5. Could you recognise this style from a single frame?

## Detective Blink series

Blink is a noir paper-cutout detective whose face is a text cursor. Put each case in `videos/case-NNN/scene.js`, start it with `//@include` of `examples/blink-world.js` (which brings the character), and read `videos/case-001/scene.js` if it exists: it is the full-length model, with Blink travelling between clues. `examples/case-001.js` is the short version. Keep: torn paper world, only his face glows (the string may glow at the reveal), cream/black/mustard with red as evidence only, captions typed by a cursor, CASE number stamp, a string that links the clues into a **meaningful shape**, and an ending that dives back into his face to loop. Change the shape and the staging in each case. Repeating the question mark would kill the surprise.
