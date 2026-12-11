"""Colours, layout, sounds and confetti."""

# The colours, and why they go together:
#   - Dusk blue is the base. Yellow sits opposite it on the colour wheel, so the
#     things you press stand out the most.
#   - Warm coral means too high and cool aqua means too low, like hot and cold.
#   - Mint is good news and pink is bad news.
# Every colour is named once here. Change one and the whole game follows.
CSS = '''
:root { color-scheme: dark; }
body {
  --bg: #232c48; --bg-top: #2f3b63;
  --panel: #2f3a5e; --raised: #3d4a75; --line: #4b5988; --edge: #1a2138; --well: rgb(22 29 54 / 45%);
  --ink: #f5f7ff; --muted: #b4bedd; --dark: #1b2240;
  --main: #ffcb47; --main-edge: #c98a14;
  --high: #ff9468; --low: #63ccff; --won: #62e3a4; --lost: #ff7c9c;
  --q-primary: var(--main) !important;
}
body {
  background: linear-gradient(var(--bg-top), var(--bg) 420px) var(--bg) no-repeat !important;
  color: var(--ink);
  font-family: "Segoe UI Variable Display", ui-rounded, "Segoe UI", system-ui, sans-serif;
  font-variant-numeric: tabular-nums;
}
/* Inside the Windows app, the app's own background shows through. */
body:has(.online) { background: transparent !important; }
.nicegui-content { padding: 0; }
.loading { width: 100%; margin-top: 40vh; text-align: center; }

/* No scrollbars. The mouse wheel, touch and the keyboard still scroll. */
* { scrollbar-width: none; }
*::-webkit-scrollbar { display: none; }

/* Instead, the bottom edge fades out while there is more to see below. */
body::after { content: ""; position: fixed; inset: auto 0 0 0; height: 56px; opacity: 0;
              pointer-events: none; background: linear-gradient(transparent, var(--bg)); }
@supports (animation-timeline: scroll()) {
  body::after { animation: more-below linear both; animation-timeline: scroll(root); }
}
@keyframes more-below { from, 85% { opacity: 1; } to { opacity: 0; } }

/* Layout: menu on top, everything else centred in the space below it */
.shell { width: 100%; min-height: 100vh; min-height: 100dvh; gap: 0; align-items: center; }
.q-tab-panels { flex: 1; width: 100%; display: flex; background: transparent !important; }
.q-tab-panels > .q-panel { flex: 1; height: auto; display: flex; }
.q-tab-panel { flex: 1; display: flex; flex-direction: column; align-items: center; padding: 12px 24px 20px; }
.screen { flex: 1; width: 100%; max-width: 560px; align-items: center; justify-content: center; gap: 0; }

/* Menu */
.menu { margin: 16px 0 8px; padding: 5px; background: var(--well); border-radius: 999px; }
.menu .q-tab { color: var(--muted); padding: 0 18px; min-height: 36px; border-radius: 999px;
               transition: color 0.15s, background 0.15s; }
.menu .q-tab:hover { color: var(--ink); }
.menu .q-tab--active { color: var(--main) !important; background: var(--raised); }
.menu .q-tab__indicator { display: none; }
.menu .q-tab__label { font-size: 15px; font-weight: 600; }

/* Text */
.muted { color: var(--muted); }
.title { font-size: 1.6rem; font-weight: 700; text-align: center; line-height: 1.3; }
.hero { font-size: clamp(4.5rem, min(19vh, 34vw), 12rem); font-weight: 700; line-height: 1.1;
        letter-spacing: -0.04em; text-align: center; }
.high { color: var(--high); }  .low { color: var(--low); }
.won  { color: var(--won); }   .lost { color: var(--lost); }
.points { color: var(--main); }

/* The panel you play in. It takes on the colour of the latest hint. */
.stage { --mood: var(--line); width: 100%; align-items: center; gap: 0; padding: 22px 28px 14px;
         border-radius: 28px; border: 2px solid color-mix(in srgb, var(--mood) 60%, transparent);
         background: color-mix(in srgb, var(--mood) 13%, var(--panel));
         transition: background 0.35s, border-color 0.35s; }
.stage:has(.title.high) { --mood: var(--high); }
.stage:has(.title.low)  { --mood: var(--low); }
.stage:has(.title.won)  { --mood: var(--won); }
.stage:has(.title.lost) { --mood: var(--lost); }
.screen.stage { flex: none; margin: auto 0; padding: 32px 28px; }
.info { min-height: 24px; margin-bottom: 20px; text-align: center; color: var(--muted); }

/* The guess box is the big number itself */
.guess-box { width: 100%; }
.guess-box .q-field__control, .guess-box .q-field__native { height: auto; padding: 0; }
.guess-box input { font-size: clamp(4.5rem, min(19vh, 34vw), 12rem); font-weight: 700; line-height: 1.1;
                   height: 1.1em !important; letter-spacing: -0.04em; text-align: center;
                   color: var(--ink) !important; caret-color: var(--main); }
.guess-box input:placeholder-shown { caret-color: transparent; }
.guess-box input::placeholder { color: color-mix(in srgb, var(--mood, var(--line)) 55%, var(--line)); opacity: 1; }

/* Buttons look like keys: they have an edge, and sink when you press them. */
.main-button, .side-button { border-radius: 16px; padding: 12px 34px; font-size: 17px; font-weight: 700;
                             margin-bottom: 5px; transition: transform 0.08s, box-shadow 0.08s, filter 0.15s; }
.main-button { background: var(--main) !important; color: var(--dark); box-shadow: 0 5px 0 var(--main-edge); }
.side-button { background: var(--raised) !important; color: var(--ink); box-shadow: 0 5px 0 var(--edge); }
.side-button.go-low  { background: var(--low) !important;  color: var(--dark); box-shadow: 0 5px 0 #2b86b5; }
.side-button.go-high { background: var(--high) !important; color: var(--dark); box-shadow: 0 5px 0 #b85a34; }
.side-button.danger  { background: var(--lost) !important; color: var(--dark); box-shadow: 0 5px 0 #b3405f; }
.main-button:hover, .side-button:hover { filter: brightness(1.08); }
.main-button:active, .side-button:active { transform: translateY(4px); box-shadow: 0 1px 0 var(--edge); }
.soft-button { color: var(--low); background: color-mix(in srgb, var(--low) 15%, transparent) !important;
               font-size: 14px; font-weight: 600; border-radius: 12px; padding: 6px 16px; margin-top: 10px; }
.soft-button:hover { background: color-mix(in srgb, var(--low) 25%, transparent) !important; }
.text-button { color: var(--muted); font-size: 14px; font-weight: 500; border-radius: 12px; }
.text-button:hover { color: var(--ink); }
.q-btn .q-focus-helper { display: none; }
.q-btn:focus-visible { outline: 3px solid var(--ink); outline-offset: 3px; }

/* Choices. The levels go from cool to hot as they get harder. */
.level { --pick: var(--main); color: var(--muted); background: var(--well) !important; border-radius: 12px;
         padding: 4px 14px; font-size: 15px; font-weight: 600; transition: color 0.15s, background 0.15s; }
.level:hover { color: var(--pick); }
.level.active { color: var(--dark); background: var(--pick) !important; }
.pick-easy { --pick: var(--won); }         .pick-medium { --pick: #bce56c; }
.pick-extreme, .pick-hard { --pick: var(--high); }
.pick-impossible { --pick: var(--lost); }  .pick-climb { --pick: var(--low); }

/* Number line and latest guesses */
.guesses { justify-content: center; gap: 4px 8px; }
.guesses > * { padding: 1px 10px; border-radius: 999px; font-weight: 700;
               background: color-mix(in srgb, currentColor 14%, var(--edge)); }
.track { position: relative; width: 100%; height: 10px; background: var(--edge); border-radius: 5px; overflow: hidden; }
.range { position: absolute; top: 0; bottom: 0; min-width: 8px; border-radius: 5px;
         background: linear-gradient(90deg, var(--low), var(--main), var(--high)); }

/* Scores, settings, pop-ups */
.stats { width: 100%; background: var(--panel); border-radius: 20px; padding: 14px 16px; }
.stats > .font-medium { font-weight: 700; }
.stat { font-size: 1.4rem; font-weight: 700; line-height: 1.3; }
.stat-large { font-size: 3rem; font-weight: 700; line-height: 1.2; letter-spacing: -0.02em; color: var(--main); }
.setting { width: 100%; padding: 16px 20px; margin-bottom: 12px; background: var(--panel); border-radius: 20px; }
.awards { width: 100%; max-width: 900px; display: grid; gap: 12px;
          grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); }
.awards > * { background: var(--panel); border-radius: 18px; padding: 12px 18px; border: 2px solid transparent; }
.awards > :has(.earned) { border-color: var(--main); background: color-mix(in srgb, var(--main) 14%, var(--panel)); }
.award-star { font-size: 1.7rem; line-height: 1; color: var(--line); }
.award-star.earned { color: var(--main); }
/* Profile menu in the top right corner */
.profile { position: absolute; top: 20px; right: 24px; color: var(--ink); background: var(--well) !important;
           font-size: 14px; font-weight: 600; border-radius: 999px; padding: 4px 16px; }
@media (max-width: 860px) { .profile { display: none; } }
.q-menu { background: var(--raised); color: var(--ink); border-radius: 14px;
          box-shadow: 0 10px 30px rgb(15 20 40 / 45%); }

/* Daily: this week, and the past year */
.day { width: 34px; height: 34px; border-radius: 50%; display: flex; align-items: center;
       justify-content: center; font-size: 13px; font-weight: 700;
       color: var(--muted); background: var(--panel); }
.day.today { box-shadow: 0 0 0 3px var(--bg), 0 0 0 5px var(--main); color: var(--ink); }
.day.win { background: var(--won); color: var(--dark); }
.day.loss { background: transparent; border: 2px solid var(--lost); color: var(--lost); }
/* Right to left, so that a narrow screen starts at today instead of a year ago. */
.year-scroll { max-width: 100%; overflow-x: auto; padding-bottom: 8px; direction: rtl; }
.year { direction: ltr; display: grid; grid-auto-flow: column; gap: 3px; width: max-content; margin: 0 auto;
        grid-template-rows: 18px repeat(7, 12px); grid-auto-columns: 12px;
        grid-template-columns: 34px; font-size: 11px; line-height: 12px; color: var(--muted); }
.year i { display: block; border-radius: 3px; background: var(--raised); }
.year i.win { background: var(--won); }
.year i.loss { background: transparent; border: 1.5px solid var(--lost); }
.year .month { white-space: nowrap; width: 0; }

/* Versus */
.player { flex: 1; align-items: center; gap: 2px; color: var(--muted); padding: 6px; border-radius: 14px;
          transition: background 0.2s; }
.player.active { color: var(--ink); background: var(--raised); }
.player-name { font-size: 1.1rem; font-weight: 700; }
.dots { font-size: 1.1rem; letter-spacing: 4px; color: var(--main); }
.name-box { width: 150px; }
.name-box input, .name-box .q-field__native { color: var(--ink) !important; }

/* Online */
.online { padding: 16px 20px; }
.online-frame { width: 100%; flex: 1; min-height: 600px; border: 0; }
.lobby-box { width: 260px; max-width: 100%; }
.lobby-box input { color: var(--ink) !important; }
.code-box input { text-transform: uppercase; letter-spacing: 0.15em; }
.room-code { font-size: clamp(3rem, 15vw, 6rem); font-weight: 700; line-height: 1.2; color: var(--main);
             letter-spacing: 0.08em; margin-right: -0.08em; user-select: all; }

/* Round review */
.review-grid { display: grid; grid-template-columns: repeat(4, auto); gap: 10px 36px; }
.review-grid .head { color: var(--muted); font-size: 13px; }

/* Guide */
.guide { width: 100%; max-width: 640px; line-height: 1.65; font-size: 16px;
         background: var(--panel); border-radius: 24px; padding: 24px 28px; margin: 20px 0; }
.guide h3 { font-size: 1.25rem; font-weight: 700; margin: 28px 0 8px; line-height: 1.3; color: var(--main); }
.guide h3:first-child { margin-top: 0; }
.guide p { margin: 0 0 12px; }
.guide ul, .guide ol { margin: 0 0 12px; padding-left: 22px; }
.guide li { margin: 4px 0; }
.guide li::marker { color: var(--low); }
.guide table { width: 100%; border-collapse: collapse; margin: 8px 0 16px; font-size: 15px; box-shadow: none;
               background: none; }
.guide th, .guide td { text-align: left; padding: 8px 12px 8px 0; border: 0; border-bottom: 1px solid var(--line); background: none; }
.guide th { color: var(--low); font-weight: 600; }

/* Phones */
@media (max-width: 600px) {
  .q-tab-panel { padding: 6px 14px 14px; }
  .menu { margin: 8px 0 4px; padding: 4px; }
  .menu .q-tab { padding: 0 8px; min-height: 34px; }
  .menu .q-tab__label { font-size: 14px; }
  .title { font-size: 1.3rem; }
  .hero, .guess-box input { font-size: clamp(4rem, min(16vh, 32vw), 9rem); }
  .stage { padding: 14px 16px 8px; border-radius: 24px; }
  .info { margin-bottom: 10px; }
  .guesses { gap: 4px; font-size: 12px; }
  .guesses > * { padding: 1px 6px; }
  .level { padding: 4px 11px; }
  .stats { padding: 10px 12px; }
  .stat-row { flex-wrap: wrap; gap: 16px 0; }
  .stage .nicegui-row > .q-btn { padding: 12px 14px; font-size: 16px; }   /* three keys on one line */
  .stat-row > * { flex: 1 1 30% !important; }
  .stat-row:has(> :nth-child(4):last-child) > * { flex-basis: 45% !important; }   /* two by two */
  .stat-large { font-size: 2.2rem; }
  .setting { padding: 14px 16px; margin-bottom: 10px; }
  .review-grid { gap: 10px 18px; }
  .guide { font-size: 15px; padding: 20px 18px; }
  .guide table { font-size: 13px; }
  .guide th, .guide td { padding-right: 8px; }
}

.q-toggle__inner--truthy { color: var(--won) !important; }
.q-dialog .q-card { background: var(--panel); color: var(--ink); border: 2px solid var(--line);
                    border-radius: 24px; box-shadow: 0 20px 60px rgb(15 20 40 / 50%); padding: 24px; }
.q-notification, .q-notification * { color: var(--dark) !important; }
.q-notification { background: var(--ink) !important; font-weight: 600;
                  border-radius: 14px; box-shadow: 0 8px 24px rgb(15 20 40 / 40%); }
.confetti { position: fixed; top: -20px; width: 8px; height: 13px; border-radius: 2px;
            z-index: 9999; pointer-events: none; }
'''

# Sounds and confetti need a little JavaScript, because the window draws them.
JAVASCRIPT = '''
<script>
const TUNES = {
  high: [[440, 0], [330, 0.09]],
  low:  [[330, 0], [440, 0.09]],
  won:  [[523, 0], [659, 0.11], [784, 0.22], [1047, 0.33]],
  lost: [[330, 0], [262, 0.16], [196, 0.32]],
};
let audio;
// Phones only allow sound after a touch, so get it ready at the first one.
for (const event of ['pointerup', 'keydown']) {
  addEventListener(event, () => { audio = audio || new AudioContext(); audio.resume(); }, { once: true });
}
function playSound(name) {
  audio = audio || new AudioContext();
  for (const [pitch, delay] of TUNES[name]) {
    const note = audio.createOscillator(), volume = audio.createGain();
    const start = audio.currentTime + delay;
    note.type = 'triangle';
    note.frequency.value = pitch;
    volume.gain.setValueAtTime(0.15, start);
    volume.gain.exponentialRampToValueAtTime(0.001, start + 0.25);
    note.connect(volume).connect(audio.destination);
    note.start(start);
    note.stop(start + 0.25);
  }
}
function throwConfetti() {
  if (matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  const colors = ['--main', '--won', '--high', '--low', '--lost'];
  for (let i = 0; i < 90; i++) {
    const piece = document.createElement('div');
    piece.className = 'confetti';
    piece.style.left = Math.random() * 100 + 'vw';
    piece.style.background = `var(${colors[i % colors.length]})`;
    document.body.appendChild(piece);
    const drift = Math.random() * 160 - 80, spin = Math.random() * 1080 - 540;
    piece.animate(
      [{ transform: 'none' },
       { transform: `translate(${drift}px, 110vh) rotate(${spin}deg)` }],
      { duration: 1500 + Math.random() * 1300, delay: Math.random() * 300, easing: 'ease-in' }
    ).onfinish = () => piece.remove();
  }
}
</script>
'''
