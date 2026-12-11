"""Colours, layout, sounds and confetti."""

# Every colour is named once here: first the light theme, then the dark one.
# The game follows whichever theme Windows is using.
CSS = '''
body {
  --bg: #fafaf9; --ink: #18181b; --muted: #6b6b73; --line: #e2e2e0;
  --high: #c2410c; --low: #1d4ed8; --won: #15803d; --lost: #b91c1c;
}
body.body--dark {
  --bg: #0e0e10; --ink: #f4f4f5; --muted: #92929b; --line: #2b2b30;
  --high: #fb923c; --low: #7aa2ff; --won: #4ade80; --lost: #f87171;
}
body {
  background: var(--bg) !important; color: var(--ink);
  font-family: "Segoe UI Variable Display", "Segoe UI", system-ui, sans-serif;
  font-variant-numeric: tabular-nums;
}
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
.menu { padding: 20px 0 8px; }
.menu .q-tab { color: var(--muted); padding: 0 18px; min-height: 36px; }
.menu .q-tab--active { color: var(--ink); }
.menu .q-tab__indicator { display: none; }
.menu .q-tab__label { font-size: 15px; font-weight: 500; }

/* Text */
.muted { color: var(--muted); }
.title { font-size: 1.6rem; font-weight: 600; text-align: center; line-height: 1.3; }
.hero { font-size: clamp(5rem, min(21vh, 36vw), 13rem); font-weight: 600; line-height: 1.1;
        letter-spacing: -0.04em; text-align: center; }
.high { color: var(--high); }  .low { color: var(--low); }
.won  { color: var(--won); }   .lost { color: var(--lost); }

/* The guess box is the big number itself */
.guess-box { width: 100%; }
.guess-box .q-field__control, .guess-box .q-field__native { height: auto; padding: 0; }
.guess-box input { font-size: clamp(5rem, min(21vh, 36vw), 13rem); font-weight: 600; line-height: 1.1;
                   height: 1.1em !important; letter-spacing: -0.04em; text-align: center;
                   color: var(--ink) !important; caret-color: var(--low); }
.guess-box input:placeholder-shown { caret-color: transparent; }
.guess-box input::placeholder { color: var(--line); opacity: 1; }

/* Buttons */
.main-button, .side-button { border-radius: 999px; padding: 12px 36px; font-size: 16px; font-weight: 600; }
.main-button { background: var(--ink); color: var(--bg); }
.side-button { border: 1px solid var(--line); color: var(--ink); }
.text-button { color: var(--muted); font-size: 14px; font-weight: 400; border-radius: 999px; }
.level { color: var(--muted); border-radius: 999px; padding: 4px 14px; font-size: 15px; font-weight: 500; }
.level.active { color: var(--ink); background: var(--line); }
.q-btn:focus-visible { outline: 2px solid var(--low); outline-offset: 3px; }

/* Number line and latest guesses */
.guesses { justify-content: center; gap: 4px 20px; }
.track { position: relative; width: 100%; height: 3px; background: var(--line); border-radius: 2px; }
.range { position: absolute; top: 0; bottom: 0; min-width: 4px; background: var(--ink); border-radius: 2px; }

/* Scores, settings, pop-ups */
.stats { width: 100%; border-top: 1px solid var(--line); padding-top: 20px; }
.stat { font-size: 1.4rem; font-weight: 600; line-height: 1.3; }
.stat-large { font-size: 3rem; font-weight: 600; line-height: 1.2; letter-spacing: -0.02em; }
.setting { width: 100%; padding: 20px 0; border-bottom: 1px solid var(--line); }
.awards { width: 100%; max-width: 900px; display: grid; gap: 18px 32px;
          grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); }
.award-star { font-size: 1.5rem; line-height: 1; color: var(--line); }
.award-star.earned { color: var(--high); }
/* Profile menu in the top right corner */
.profile { position: absolute; top: 20px; right: 24px; color: var(--muted); font-size: 14px;
           font-weight: 500; border-radius: 999px; padding: 4px 14px; }
@media (max-width: 860px) { .profile { display: none; } }
.q-menu { background: var(--bg); color: var(--ink); border: 1px solid var(--line);
          border-radius: 12px; box-shadow: none; }

/* Daily: this week, and the past year */
.day { width: 32px; height: 32px; border-radius: 50%; display: flex; align-items: center;
       justify-content: center; font-size: 13px; font-weight: 600;
       color: var(--muted); background: var(--line); }
.day.today { box-shadow: 0 0 0 2px var(--bg), 0 0 0 4px var(--muted); }
.day.win { background: var(--won); color: var(--bg); }
.day.loss { background: transparent; border: 2px solid var(--lost); color: var(--lost); }
/* Right to left, so that a narrow screen starts at today instead of a year ago. */
.year-scroll { max-width: 100%; overflow-x: auto; padding-bottom: 8px; direction: rtl; }
.year { direction: ltr; display: grid; grid-auto-flow: column; gap: 3px; width: max-content; margin: 0 auto;
        grid-template-rows: 18px repeat(7, 12px); grid-auto-columns: 12px;
        grid-template-columns: 34px; font-size: 11px; line-height: 12px; color: var(--muted); }
.year i { display: block; border-radius: 3px; background: var(--line); }
.year i.win { background: var(--won); }
.year i.loss { background: transparent; border: 1.5px solid var(--lost); }
.year .month { white-space: nowrap; width: 0; }

/* Versus */
.player { flex: 1; align-items: center; gap: 2px; color: var(--muted); }
.player.active { color: var(--ink); }
.player-name { font-size: 1.1rem; font-weight: 600; }
.dots { font-size: 1.1rem; letter-spacing: 4px; }
.name-box { width: 150px; }
.name-box input, .name-box .q-field__native { color: var(--ink) !important; }

/* Online */
.online { padding: 24px 20px; }
.online-frame { width: 100%; flex: 1; min-height: 560px; border: 0; color-scheme: normal; }
.lobby-box { width: 260px; }
.lobby-box input { color: var(--ink) !important; }
.code-box input { text-transform: uppercase; letter-spacing: 0.15em; }
.room-code { font-size: clamp(3rem, 16vw, 6rem); font-weight: 600; line-height: 1.2;
             letter-spacing: 0.08em; margin-right: -0.08em; user-select: all; }

/* Round review */
.review-grid { display: grid; grid-template-columns: repeat(4, auto); gap: 10px 36px; }
.review-grid .head { color: var(--muted); font-size: 13px; }

/* Guide */
.guide { width: 100%; max-width: 640px; line-height: 1.65; font-size: 16px; }
.guide h3 { font-size: 1.25rem; font-weight: 600; margin: 28px 0 8px; line-height: 1.3; }
.guide h3:first-child { margin-top: 0; }
.guide p { margin: 0 0 12px; }
.guide ul, .guide ol { margin: 0 0 12px; padding-left: 22px; }
.guide li { margin: 4px 0; }
.guide table { width: 100%; border-collapse: collapse; margin: 8px 0 16px; font-size: 15px; box-shadow: none; }
.guide th, .guide td { text-align: left; padding: 8px 12px 8px 0; border: 0; border-bottom: 1px solid var(--line); background: none; }
.guide th { color: var(--muted); font-weight: 500; }

.danger { color: var(--lost); }

/* Phones */
@media (max-width: 600px) {
  .q-tab-panel { padding: 8px 16px 16px; }
  .menu { padding: 12px 0 4px; }
  .menu .q-tab { padding: 0 8px; }
  .menu .q-tab__label { font-size: 14px; }
  .title { font-size: 1.35rem; }
  .guesses { gap: 4px 10px; font-size: 13px; }
  .level { padding: 4px 11px; }
  .stat-row { flex-wrap: wrap; row-gap: 16px; }
  .stat-row > * { flex: 1 1 30% !important; }
  .stat-row:has(> :nth-child(4):last-child) > * { flex-basis: 45% !important; }   /* two by two */
  .stat-large { font-size: 2.2rem; }
  .review-grid { gap: 10px 18px; }
  .guide { font-size: 15px; }
  .guide table { font-size: 13px; }
  .guide th, .guide td { padding-right: 8px; }
}

.q-toggle__inner--truthy { color: var(--won) !important; }
.q-dialog .q-card { background: var(--bg); color: var(--ink); border: 1px solid var(--line);
                    border-radius: 16px; box-shadow: none; padding: 24px; }
.q-notification, .q-notification * { color: var(--bg) !important; }
.q-notification { background: var(--ink) !important;
                  border-radius: 999px; box-shadow: none; }
.confetti { position: fixed; top: -20px; width: 7px; height: 12px; border-radius: 2px;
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
  const colors = ['--won', '--high', '--low', '--ink'];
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
