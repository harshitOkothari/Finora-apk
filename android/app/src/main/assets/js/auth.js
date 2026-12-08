/* Finora auth: email + Google sign-in, device PIN lock, theme, boot */
/* Google blocks its sign-in inside app browsers, so inside the Android app we use email and password only */
const TAGS = ['Your money, made clear.', 'Track. Understand. Decide.', 'Quiet, careful money tracking.', 'Every rupee, accounted for.'];
let tagTimer = 0;
function applyTheme(k) { if (k) localStorage.setItem('mode', k); const m = localStorage.getItem('mode') || 'system', dark = m === 'dark' || (m === 'system' && matchMedia('(prefers-color-scheme: dark)').matches);
  document.documentElement.dataset.theme = dark ? 'dark' : 'light'; try { if (NATIVE()) FinoraApp.setTheme(dark); } catch (e) {} const tc = document.querySelector('meta[name=theme-color]'); if (tc) tc.content = dark ? '#0B0C09' : '#F6F4EC'; }
matchMedia('(prefers-color-scheme: dark)').addEventListener('change', () => applyTheme());
const gate = h => { clearInterval(tagTimer); const g = $('#gate'); g.innerHTML = `<div class="gw">${h}</div>`; g.classList.add('show'); document.body.classList.add('gated'); g.scrollTop = 0; };
const hideGate = () => { clearInterval(tagTimer); $('#gate').classList.remove('show'); document.body.classList.remove('gated'); };
document.addEventListener('pointermove', e => { const m = document.querySelector('#gate.show .hello-lg .mark'); if (!m) return; const dx = (e.clientX / innerWidth - .5) * 2, dy = (e.clientY / innerHeight - .5) * 2; m.style.transform = `perspective(500px) rotateY(${dx * 16}deg) rotateX(${-dy * 16}deg)`; });

function goalStep() {
  gate(`<div class="hello-lg">${logo(60, false)}<h2 style="margin-top:12px">Welcome, ${esc((ME.name || '').split(' ')[0])}</h2><p class="tag">One optional question to personalise your dashboard.</p></div><label>How much do you want to spend per month?</label>${amtField('w-goal', '')}
    <div class="chips">${[10000, 20000, 30000, 50000].map(n => `<button type="button" onclick="bump('w-goal',${n})">${inr(n)}</button>`).join('')}</div><button class="btn" id="w-ok" data-ok>Let’s go</button><button class="lnk" style="display:block;margin:14px auto 0" onclick="startApp()">Skip for now</button>`);
  $('#w-ok').onclick = async () => { const g = num('w-goal'); try { if (g > 0) ME = await api('/settings', { method: 'POST', body: { goal: g } }); } catch (e) {} startApp(); };
}

/* ----- device PIN lock (shuffled keypad, kept on this phone only) ----- */
const sha = async s => [...new Uint8Array(await crypto.subtle.digest('SHA-256', new TextEncoder().encode(s)))].map(b => b.toString(16).padStart(2, '0')).join('');
function pinPad({ title, sub = '', onDone, extra = '' }) {
  let pin = ''; const digits = [...'0123456789'].sort(() => Math.random() - .5);
  gate(`<div class="pin">${logo(52, false)}<h2>${title}</h2><p class="mu">${sub}</p><div class="dots" id="dots">${'<i></i>'.repeat(4)}</div><p class="err" id="perr"></p>
    <div class="keys" id="keys">${digits.slice(0, 9).map(d => `<button data-d="${d}">${d}</button>`).join('')}<button data-act="del" aria-label="Delete" style="font-size:20px">⌫</button><button data-d="${digits[9]}">${digits[9]}</button><button data-act="x" aria-label="Cancel" style="font-size:20px">✕</button></div>${extra}</div>`);
  const draw = () => document.querySelectorAll('#dots i').forEach((d, i) => d.classList.toggle('on', i < pin.length));
  const bad = m => { $('#perr').textContent = m; $('#dots').classList.add('shake'); setTimeout(() => { $('#dots')?.classList.remove('shake'); pin = ''; draw(); }, 420); };
  const press = async k => { if (k === 'x') { onDone(null); return; } if (k === 'del') pin = pin.slice(0, -1); else if (pin.length < 4) pin += k; draw(); if (pin.length === 4) { const r = await onDone(pin); if (r) bad(r); } };
  $('#keys').onclick = e => { const b = e.target.closest('button'); if (b) press(b.dataset.d ?? b.dataset.act); };
  window.pinKey = e => { if (!$('#keys')) return; if (/^\d$/.test(e.key)) press(e.key); else if (e.key === 'Backspace') press('del'); };
}
document.addEventListener('keydown', e => window.pinKey && window.pinKey(e));
async function lockToggle() {
  const cur = JSON.parse(localStorage.getItem('lock') || 'null');
  if (cur) return pinPad({ title: 'Turn off app lock', sub: 'Enter your PIN', onDone: async p => { if (!p) { hideGate(); render(); return; } if (await sha(p + cur.s) !== cur.h) return 'Wrong PIN'; localStorage.removeItem('lock'); hideGate(); toast('App lock off'); render(); } });
  pinPad({ title: 'Choose a PIN', sub: '4 digits, kept on this phone', onDone: p1 => { if (!p1) { hideGate(); render(); return; }
    pinPad({ title: 'Type it again', sub: 'Just to be sure', onDone: async p2 => { if (!p2) { hideGate(); render(); return; } if (p1 !== p2) { setTimeout(lockToggle, 450); return "Those didn't match"; }
      const s = crypto.getRandomValues(new Uint8Array(8)).join(''); localStorage.setItem('lock', JSON.stringify({ s, h: await sha(p1 + s) })); hideGate(); toast('App lock on'); render(); } }); } });
}
function showLock() { const cur = JSON.parse(localStorage.getItem('lock')); pinPad({ title: `Welcome back${(ME.name || '').split(' ')[0] ? ', ' + esc((ME.name || '').split(' ')[0]) : ''}`, sub: 'Enter your PIN', onDone: async p => { if (!p) return; if (await sha(p + cur.s) !== cur.h) return 'Wrong PIN'; startApp(true); },
  extra: '<div class="pin-foot"><button type="button" class="lnk" onclick="forgotPin()">Forgot PIN?</button></div>' }); }
const forgotPin = () => openPop(`<div class="dlg"><p><b>Forgot your PIN?</b><br><span class="mu">The PIN is stored only on this phone, so it cannot be recovered. You can remove it, but that also erases your payments, cards and reminders on this phone.</span></p><div class="two2"><button class="btn ghost" onclick="closePop()">Cancel</button><button class="btn danger" onclick="resetLock()">Remove and erase</button></div></div>`);
async function resetLock() { try { await api('/data/clear', { method: 'POST', body: { confirm: 'ERASE' } }); } catch (e) {} localStorage.removeItem('lock'); closePop(); location.reload(); }
let hiddenAt = 0;
document.addEventListener('visibilitychange', () => { if (document.hidden) hiddenAt = Date.now(); else if (hiddenAt && Date.now() - hiddenAt > 60000 && TOKEN.get() && localStorage.getItem('lock') && !$('#gate').classList.contains('show')) showLock(); });

/* ----- boot ----- */
/* the start-up animation always plays to the end (about 2.6 seconds, tap to skip), then fades out */
function endSplash(skip) { const s = $('#splash'); if (s && (skip || !s.dataset.ending)) { s.dataset.ending = '1'; setTimeout(() => { s.classList.add('out'); setTimeout(() => s.remove(), 600); }, skip ? 0 : Math.max(0, 2600 - performance.now())); } }
document.addEventListener('click', e => { if (e.target.closest && e.target.closest('#splash')) endSplash(true); });
async function startApp(fromLock) {
  hideGate(); if (!fromLock) { closeSheet(); closePop(); }
  try { [ME, cards] = await Promise.all([api('/me'), api('/cards')]); } catch (e) { return; }
  try { const r = await fetch('/logos/index.json'); if (r.ok) LOGOS = await r.json(); } catch (e) {}
  nativeSession(); tab = 'home'; prevTab = null; await render(); setTimeout(finHint, 9000);
  endSplash();
  if (location.hash === '#wrap') { history.replaceState(null, '', location.pathname); setTimeout(() => openWrap('week'), 600); }          // opened from the Sunday notification
}
async function boot() {
  applyTheme();
  const done = endSplash;
  try { CFG = await (await fetch('/api/config')).json(); ME = await api('/me'); }
  catch (e) { done(); return gate(`<div class="hello-lg">${logo(60, false)}<h2 style="margin-top:12px">Could not start</h2><p class="tag">${esc(e.message || 'Please close and open the app again.')}</p></div><button class="btn" onclick="location.reload()">Try again</button>`); }
  if (!ME.name) { done(); return firstRun(); }
  if (localStorage.getItem('lock')) { done(); return showLock(); }
  startApp();
}
/* first time on this phone: just a name. There is no account, no email and no password. */
function firstRun() {
  gate(`<div class="hello-lg">${logo(78)}<p class="tag" id="tag">${TAGS[0]}</p></div>
    <div class="feat"><div><span class="q">${ic('zap', 18)}</span>Add a payment in ten seconds</div><div><span class="q">${ic('lend', 18)}</span>Lend, split and get paid back on time</div><div><span class="q">${ic('shield', 18)}</span>Everything stays on this phone, nothing is uploaded</div></div>
    <label>Your name</label><input id="a-name" placeholder="What should we call you?" maxlength="40" autocomplete="given-name">
    <button class="btn" id="a-ok" data-ok>Get started</button>
    <div class="links"><button onclick="legalSheet('terms')">Terms</button><button onclick="legalSheet('privacy')">Privacy</button><button onclick="contactSheet()">Contact</button></div>`);
  let n = 0; tagTimer = setInterval(() => { const t = $('#tag'); if (!t) return; t.style.opacity = 0; setTimeout(() => { t.textContent = TAGS[++n % TAGS.length]; t.style.opacity = 1; }, 250); }, 3200);
  $('#a-ok').onclick = async () => { const b = $('#a-ok'); b.disabled = true; try { const r = await api('/setup', { method: 'POST', body: { name: $('#a-name').value } }); ME = r.user; goalStep(); } catch (e) { toast(e.message); b.disabled = false; } };
}
document.addEventListener('keydown', e => { if (e.key === 'Escape') { if ($('#popw').classList.contains('show')) closePop(); else closeSheet(); } });
boot();
