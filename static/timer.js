/* Pomodoro timer for the dashboard.
 *
 * - Counts down from an end timestamp, so the time stays correct even when the
 *   browser slows down timers in a background tab.
 * - Saves its state in localStorage, so it keeps going when you open another
 *   page of the app and come back.
 * - "Pop out" moves the whole timer card into a small always-on-top window
 *   (Document Picture-in-Picture in Chrome/Edge, a small pop-up window in
 *   Firefox and Safari). Closing that window puts the card back on the page.
 */
(() => {
  const card = document.getElementById('pomo-card');
  if (!card) return;

  const pomo = card.querySelector('#pomo');
  const timeEl = pomo.querySelector('.time');
  const startBtn = pomo.querySelector('.b-start');
  const pauseBtn = pomo.querySelector('.b-pause');
  const resetBtn = pomo.querySelector('.b-reset');
  const pipBtn = pomo.querySelector('.pip-btn');
  const logForm = pomo.querySelector('.logform');
  const fsBox = pomo.querySelector('#fs');
  const modeBtns = [...pomo.querySelectorAll('.modes button')];

  const LEN = {
    focus: Number(pomo.dataset.focus) || 1500,
    short: Number(pomo.dataset.short) || 300,
    long: Number(pomo.dataset.long) || 900,
  };
  const LABEL = { focus: 'Focus', short: 'Short break', long: 'Long break' };
  const KEY = 'aral-tayo-timer:' + (pomo.dataset.user || '');
  const BASE_TITLE = document.title;
  const STALE_MS = 12 * 60 * 60 * 1000; // forget a finished timer after 12 hours

  /* ---------- state ---------- */
  // st = { mode, running, endAt (ms), remaining (seconds, used while not running), len }
  let st = loadState();

  function freshState(mode = 'focus') {
    return { mode, running: false, endAt: 0, remaining: LEN[mode], len: LEN[mode] };
  }

  function loadState() {
    try {
      const s = JSON.parse(localStorage.getItem(KEY));
      if (s && LEN[s.mode] !== undefined && s.len === LEN[s.mode]) {
        const finishedAgo = Date.now() - (s.endAt || 0);
        if (!(s.running && finishedAgo > STALE_MS) && !(!s.running && s.remaining === 0 && finishedAgo > STALE_MS)) {
          return s;
        }
      }
    } catch (e) { /* storage blocked or bad data: start fresh */ }
    return freshState();
  }

  function saveState() {
    try { localStorage.setItem(KEY, JSON.stringify(st)); } catch (e) { /* ignore */ }
  }

  const left = () => (st.running ? Math.max(0, Math.ceil((st.endAt - Date.now()) / 1000)) : st.remaining);
  const fmt = (s) => String(Math.floor(s / 60)).padStart(2, '0') + ':' + String(s % 60).padStart(2, '0');

  /* ---------- sound ---------- */
  let audioCtx = null;
  function unlockAudio() {
    try {
      audioCtx = audioCtx || new (window.AudioContext || window.webkitAudioContext)();
      if (audioCtx.state === 'suspended') audioCtx.resume();
    } catch (e) { /* no audio available */ }
  }
  document.addEventListener('pointerdown', unlockAudio, { once: true });

  function beep() {
    if (!audioCtx) return;
    const t0 = audioCtx.currentTime;
    for (let i = 0; i < 3; i++) {
      const o = audioCtx.createOscillator();
      const g = audioCtx.createGain();
      const t = t0 + i * 0.35;
      o.frequency.value = 880;
      g.gain.setValueAtTime(0.0001, t);
      g.gain.exponentialRampToValueAtTime(0.25, t + 0.02);
      g.gain.exponentialRampToValueAtTime(0.0001, t + 0.25);
      o.connect(g).connect(audioCtx.destination);
      o.start(t);
      o.stop(t + 0.3);
    }
  }

  /* ---------- drawing ---------- */
  function phase() {
    const r = left();
    if (st.running) return 'running';
    if (r === 0) return 'done';
    return r === LEN[st.mode] ? 'idle' : 'paused';
  }

  function render() {
    const r = left();
    const p = phase();
    timeEl.textContent = fmt(r);
    pomo.dataset.state = p;
    startBtn.textContent = p === 'paused' ? 'Resume' : 'Start';
    startBtn.hidden = p === 'running';
    pauseBtn.hidden = p !== 'running';
    logForm.hidden = !(st.mode === 'focus' && p === 'done');
    modeBtns.forEach((b) => {
      const on = b.dataset.mode === st.mode;
      b.classList.toggle('on', on);
      b.setAttribute('aria-pressed', on ? 'true' : 'false');
    });
    const title = p === 'running' ? `${fmt(r)} ${LABEL[st.mode]} - ${BASE_TITLE}`
      : p === 'done' ? `Time's up! - ${BASE_TITLE}` : BASE_TITLE;
    document.title = title;
    if (pipWin && !pipWin.closed) pipWin.document.title = title;
  }

  /* ---------- ticking ---------- */
  // The interval runs in whichever window currently shows the card, so a hidden
  // main tab can't slow it down while the pop-out is on screen.
  let pipWin = null;
  let ticker = null;
  let tickerWin = null;

  function schedule() {
    if (ticker !== null && tickerWin) tickerWin.clearInterval(ticker);
    ticker = null;
    tickerWin = null;
    if (st.running) {
      tickerWin = pipWin && !pipWin.closed ? pipWin : window;
      ticker = tickerWin.setInterval(tick, 250);
    }
  }

  function tick() {
    if (st.running && left() === 0) {
      st.running = false;
      st.remaining = 0;
      saveState();
      schedule();
      beep();
    }
    render();
  }

  /* ---------- controls ---------- */
  function start() {
    unlockAudio();
    if (st.remaining <= 0) st.remaining = LEN[st.mode];
    st.endAt = Date.now() + st.remaining * 1000;
    st.running = true;
    saveState();
    schedule();
    render();
  }

  function pause() {
    st.remaining = left();
    st.running = false;
    saveState();
    schedule();
    render();
  }

  function reset(mode = st.mode) {
    st = freshState(mode);
    saveState();
    schedule();
    render();
  }

  startBtn.addEventListener('click', start);
  pauseBtn.addEventListener('click', pause);
  resetBtn.addEventListener('click', () => reset());
  modeBtns.forEach((b) => b.addEventListener('click', () => reset(b.dataset.mode)));

  // Logging a session: start the next timer from scratch, and never submit the
  // form inside the small window (it would load the whole site in there).
  logForm.addEventListener('submit', (e) => {
    st = freshState();
    saveState();
    if (pipWin && !pipWin.closed) {
      e.preventDefault();
      bringBack();
      logForm.submit();
    }
  });

  // Another tab changed the timer: follow it.
  window.addEventListener('storage', (e) => {
    if (e.key !== KEY) return;
    st = loadState();
    schedule();
    render();
  });
  document.addEventListener('visibilitychange', () => { if (!document.hidden) tick(); });

  /* ---------- pop out ---------- */
  const placeholder = document.createElement('div');
  placeholder.className = 'card pip-placeholder';
  placeholder.innerHTML = '<h2>Pomodoro Timer</h2><p class="note-s">The timer is in its own window.</p>' +
    '<button type="button" class="btn">Bring it back</button>';
  placeholder.querySelector('button').addEventListener('click', () => { if (pipWin) pipWin.close(); });

  function copyStyles(win) {
    const doc = win.document;
    const root = document.documentElement;
    doc.documentElement.lang = root.lang;
    if (root.dataset.theme) doc.documentElement.dataset.theme = root.dataset.theme;
    const meta = doc.createElement('meta');
    meta.name = 'viewport';
    meta.content = 'width=device-width, initial-scale=1';
    doc.head.append(meta);
    for (const sheet of document.styleSheets) {
      try {
        const style = doc.createElement('style');
        style.textContent = [...sheet.cssRules].map((r) => r.cssText).join('\n');
        doc.head.append(style);
      } catch (e) { // cross-origin sheet (the web font): link it instead
        if (sheet.href) {
          const link = doc.createElement('link');
          link.rel = 'stylesheet';
          link.href = sheet.href;
          doc.head.append(link);
        }
      }
    }
  }

  async function popOut() {
    if (pipWin && !pipWin.closed) { pipWin.close(); return; }
    fsBox.checked = false;

    let win = null;
    if ('documentPictureInPicture' in window) {
      try {
        win = await window.documentPictureInPicture.requestWindow({ width: 380, height: 470 });
      } catch (e) { win = null; }
    }
    if (!win) win = window.open('', 'aral-tayo-timer', 'popup=yes,width=380,height=490');
    if (!win) {
      pipBtn.textContent = 'Pop-up blocked';
      setTimeout(() => { pipBtn.textContent = 'Pop out'; }, 2500);
      return;
    }

    win.document.body.replaceChildren();
    copyStyles(win);
    win.document.body.className = 'pip';

    pipWin = win;
    card.before(placeholder);
    win.document.body.append(card);
    pipBtn.textContent = 'Back to page';
    win.addEventListener('pagehide', bringBack);
    schedule();
    render();
  }

  function bringBack() {
    if (!pipWin) return;
    const win = pipWin;
    pipWin = null;
    if (placeholder.parentNode) placeholder.replaceWith(card);
    pipBtn.textContent = 'Pop out';
    schedule();
    render();
    if (!win.closed) win.close();
  }

  pipBtn.addEventListener('click', popOut);
  // Leaving the dashboard closes the small window (its timer would otherwise freeze).
  window.addEventListener('pagehide', () => { if (pipWin && !pipWin.closed) pipWin.close(); });

  /* ---------- go ---------- */
  schedule();
  tick();
})();
