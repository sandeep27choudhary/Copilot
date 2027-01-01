# Craft: what great animators do, as numbers

Contents: timing, easing, anticipation, follow-through, squash, arcs, acting, camera, staging, impact recipe, type, sound, fixes.

Times are in seconds. They are starting points: exaggerate by 30% more than feels polite, look, then pull back.

## Timing: contrast, not speed
| Action | Time |
|---|---|
| Eye dart, blink | 0.07-0.13 |
| Snap, hit, grab | 0.08-0.17 |
| Head turn, small gesture | 0.2-0.35 |
| Hop | 0.4-0.6 |
| Camera whip | 0.35-0.6 |
| Big reveal pull-out | 1.0-1.4 |
| Hold so a pose reads | 0.3-0.5 minimum |
| Hold after a joke or reveal | 0.8-1.5 |

Fast actions need stillness on both sides. If everything takes 0.5 s, nothing has weight. Heavy things start slowly and stop hard. Light things start instantly and drift.

## Easing by intent
- Enters and wants attention: `K.spring` (freq 3-4, damp 0.5).
- Falls or slams: accelerate only (`inCubic`), with **no** ease-out. The surface stops it.
- Hero move between poses: `K.ease.snappy`.
- Travels through several points: `K.flow`, so it never stops at a key.
- Leaves: `inBack`, about 0.15 s. Exits are twice as fast as entrances.
- Never use linear for bodies or cameras. It is right for conveyor motion and rotation at constant speed.

## Anticipation -> action -> overshoot -> settle
Before a big move, go the opposite way for 0.2-0.35 s, hold the coil for about 0.08 s, release in 0.12-0.16 s, overshoot by 10-20%, settle in 0.3-0.5 s. The coil is what the audience feels as force.

## Follow-through and overlap
Nothing arrives all at once. Order: hips -> chest -> head (0.05 s late) -> arms -> hands -> cloth, hair, tail (0.15-0.3 s late). Get it free with `K.follow(bodyMotion, {freq, damp})`: head 3.5/0.4, coat or hair 2/0.25, antenna 4/0.15. Lower freq means heavier and later. Lower damp means wobblier. Clamp the offset so extreme moves do not break the drawing.

## Squash and stretch
Keep volume: scale (1/sqrt(s), s). Stretch along velocity while moving, squash for only 0.05-0.1 s on contact, then ring out. 5-10% reads as stiff, 15-25% as cartoon, 40% as rubber. Anchor at the contact point.

## Arcs
Living things move on arcs. A hand travelling between two keys needs a midpoint pushed off the straight line. Machines move straight, which is a useful contrast.

## Acting
- **Eyes lead.** The eyes move 0.1-0.15 s before the head, the head before the body.
- **Thought happens in the pause.** Look -> hold -> blink -> react. The blink sells the thought.
- One idea per pose. Tilt the head for doubt, lean in for interest, drop the shoulders for tired.
- Reactions beat actions: show the result on a face.
- Break symmetry. Offset arms, tilt hips, vary the timing of left and right.
- Moving hold: during any hold keep breathing (1-2% scale over 3-4 s) or a slow drift.

## Camera
- One reason per move: reveal, follow, or intensify. Otherwise hold with a slow 1-3% push.
- Zoom in log space with pan tied to it: `K.dolly`. A linear zoom looks like software.
- Lead the subject slightly, arrive after it, and roll 1-1.5 degrees on travels.
- Depth: put something at depth 1.3-1.6 passing close to the lens and something at 0.6-0.9 behind.
- Shake only on impact, gone within 0.4 s.
- A change of scale (extreme close-up <-> very wide) is the cheapest spectacle there is.

## Staging
- One focal point per beat: the brightest, sharpest, most saturated, or only moving thing. Never two.
- Squint test: subject and background need clearly different values.
- Vertical safe area at 1080x1920: keep faces and text inside x 60-960, y 220-1500. App buttons cover the right edge and the bottom. A reliable layout is clue on top, character's face below it, caption at y 1410.
- Longer than 20 s: keep the character in every scene, give them one job per clue, and alternate medium shots with punch-ins so the scale changes every 2-3 s.
- Backgrounds: rich in detail, poor in contrast.

## Impact recipe
Shadow grows (0.4 s) -> character notices (eyes, 0.15 s) -> near silence -> fast fall accelerating into contact -> on the contact frame: shake, squash, debris, low thud, bright transient -> hold 0.2 s -> character reacts bigger than expected -> debris drifts for 1 s -> deadpan beat.

## Type
At most 3-4 words per line and 2 lines. Leave a finished line up for at least 0.3 s per word. Give letters a behaviour that belongs to the world: typed, stamped, torn, inked. Two weights at most. Captions support the picture and never describe it.

## Sound
- Whooshes peak **before or at** the action and hits land exactly on contact.
- Layer an impact: low body + sharp click + texture (paper, debris).
- Drop the music for 0.2-0.4 s before the biggest moment. Silence is the loudest cue.
- Raise pitch step by step through a chain of repeated events to build expectation.
- Phone speakers lose everything under about 150 Hz, so give every bass sound a mid-range component.

## Symptom -> fix
| Looks | Because | Do |
|---|---|---|
| Floaty | Ease-out before contact | Accelerate into it, stop dead, then ring |
| Robotic | Everything starts and stops together | Offset parts 0.05-0.2 s, add `K.follow` |
| Cheap | Even spacing, no holds | Shorten moves, lengthen holds |
| Busy | Two focal points, high-contrast background | Dim and blur everything but one thing |
| Strobing | Fast motion with too few blur samples | `--samples 16` |
| Double image | Value jumps inside one frame | Ramp it over 0.02-0.03 s |
| Hit lands late | `K.follow` on a hand lags about 0.05 s | Key the strike 0.05 s before the contact cue |
| Slideshow | Camera stops at every key | `K.flow` for the travel |
