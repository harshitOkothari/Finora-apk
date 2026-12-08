/* Wrap: a story-style recap of your week or month (like Spotify Wrapped), with roast lines.
   Tap right for next, left for back, hold to pause. Everything is worked out on the phone. */
let WRAP = null;
const roastOn = () => localStorage.getItem('roast') !== 'off';

function wrapSlides(d, roast) {
  const line = c => esc(roast ? c.roast : c.fact);
  const typ = (c, i) => `<div class="rt in" style="--i:${i}"><span class="rtag">${roast ? 'FINORA SAYS' : 'THE FACT'}</span><p data-type="${esc(roast ? c.roast : c.fact)}"></p></div>`;
  const per = d.period === 'month' ? 'month' : 'week', C = d.cards, S = [];
  const coins = n => Array.from({ length: n }, (_, i) => `<i class="coin" style="--x:${(i * 37 + 8) % 92}%;--s:${14 + (i * 7) % 22}px;--t:${(i % 6) * .5}s"></i>`).join('');
  S.push(`<section class="ws c-lime"><div class="coins">${coins(9)}</div><p class="in k" style="--i:0">YOUR ${per.toUpperCase()}</p><h1 class="in big1" style="--i:1">Wrapped</h1><p class="in sub" style="--i:2">${esc(d.label)}</p>
    <p class="in hint2" style="--i:4">${d.empty ? 'Nothing to wrap yet' : roast ? 'Ready to get roasted?' : 'Here is how it went'}</p></section>`);
  if (d.empty) {
    S.push(`<section class="ws c-sky"><h2 class="in" style="--i:0">Nothing here yet</h2><p class="in sub" style="--i:1">Add a few payments and come back. Your bank messages are saved automatically once capture is on.</p><div class="acts2"><button class="wbtn" data-act="close">Close</button></div></section>`);
    return S;
  }
  const up = d.change != null && d.change > 0;
  S.push(`<section class="ws c-coral"><p class="in k" style="--i:0">YOU SPENT</p><div class="in num" style="--i:1" data-count="${d.total}">${inr(0)}</div>
    ${d.change != null ? `<p class="in chg ${up ? 'up' : 'dn'}" style="--i:2">${up ? '▲' : '▼'} ${Math.abs(d.change)}% vs last ${per}</p>` : ''}<p class="in sub" style="--i:3">${d.count} payments · about ${inr(d.per_day)} a day</p>${typ(C.total, 4)}</section>`);
  if (C.category) {
    const tc = d.top_cat, r = 54, circ = 2 * Math.PI * r;
    S.push(`<section class="ws c-lime"><div class="mq"><span>${esc(tc.name.toUpperCase())} · ${esc(tc.name.toUpperCase())} · ${esc(tc.name.toUpperCase())} · ${esc(tc.name.toUpperCase())} · </span></div>
      <p class="in k" style="--i:0">YOUR TOP CATEGORY</p><div class="ringw in" style="--i:1"><svg viewBox="0 0 140 140"><circle cx="70" cy="70" r="${r}" class="rg0"/><circle cx="70" cy="70" r="${r}" class="rg1" style="--c:${circ};--o:${circ * (1 - tc.pct / 100)}"/></svg><b data-count="${tc.pct}" data-suffix="%">0%</b></div>
      <h2 class="in" style="--i:2">${esc(tc.name)}</h2><div class="bars3 in" style="--i:3">${d.categories.map((c, i) => `<div><span>${esc(c.name)}</span><em style="--w:${c.pct}%;--j:${i}"></em><b>${inr(c.amount)}</b></div>`).join('')}</div>${typ(C.category, 4)}</section>`);
  }
  if (C.payee) S.push(`<section class="ws c-sky"><div class="pulse"><i></i><i></i><i></i></div><p class="in k" style="--i:0">YOUR #1 PAYEE</p><h1 class="in big2" style="--i:1">${esc(d.top_payee.name)}</h1>
      <p class="in num2" style="--i:2"><b data-count="${d.top_payee.count}">0</b> times · ${inr(d.top_payee.amount)}</p>${typ(C.payee, 3)}</section>`);
  if (C.biggest) S.push(`<section class="ws c-amber"><p class="in k" style="--i:0">BIGGEST SINGLE SPEND</p><div class="slam num" data-count="${d.biggest.amount}">${inr(0)}</div>
      <p class="in sub" style="--i:3">${esc(d.biggest.merchant || 'Someone')} · ${esc(d.biggest.day)}</p>${typ(C.biggest, 4)}</section>`);
  if (C.days) {
    const mx = Math.max(...d.weekdays.map(x => x.amount), 1);
    S.push(`<section class="ws c-coral"><p class="in k" style="--i:0">YOUR DANGER DAY</p><h2 class="in" style="--i:1">${['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'][d.danger]}</h2>
      <div class="wb in" style="--i:2">${d.weekdays.map((x, i) => `<div class="${i === d.danger ? 'hot' : ''}"><i style="--h:${Math.max(x.amount / mx * 100, 3)}%;--j:${i}"></i><span>${x.d}</span></div>`).join('')}</div>${typ(C.days, 3)}</section>`);
  }
  S.push(`<section class="ws c-sky"><div class="moon"></div><p class="in k" style="--i:0">AFTER 11 PM</p><div class="in num" style="--i:1"><b data-count="${d.late_night}">0</b></div><p class="in sub" style="--i:2">late-night payments · ${d.no_spend_days} no-spend days</p>${typ(C.habits, 3)}</section>`);
  S.push(`<section class="ws c-lime"><div class="rain">${coins(14)}</div><p class="in k" style="--i:0">MONEY IN, MONEY OUT</p>
    <div class="in two3" style="--i:1"><div><span>IN</span><b data-count="${d.received}">${inr(0)}</b></div><div><span>OUT</span><b data-count="${d.total}">${inr(0)}</b></div></div>
    ${d.people_owe > 0 ? `<p class="in chg up" style="--i:2">${d.people_owe_n} ${d.people_owe_n === 1 ? 'person owes' : 'people owe'} you ${inr(d.people_owe)}</p>` : ''}${typ(C.money, 3)}</section>`);
  S.push(`<section class="ws c-amber fin"><p class="in k" style="--i:0">YOUR ${per.toUpperCase()}, IN ONE LINE</p><h1 class="in shim" style="--i:1">${esc(C.verdict.title)}</h1><p class="in sub" style="--i:2">${esc(roast ? C.verdict.roast : C.verdict.fact)}</p>
    <div class="acts2 in" style="--i:3"><button class="wbtn solid" data-act="save">Save as image</button><button class="wbtn" data-act="${per === 'week' ? 'month' : 'week'}">See the ${per === 'week' ? 'month' : 'week'}</button><button class="wbtn" data-act="replay">Replay</button><button class="wbtn" data-act="close">Close</button></div></section>`);
  return S;
}

async function openWrap(period = 'week') {
  closeWrap(true);
  let d; try { d = await api('/wrap?period=' + period); } catch (e) { return toast(e.message || 'Could not open your Wrap'); }
  const roast = roastOn(), slides = wrapSlides(d, roast), el = document.createElement('div');
  el.id = 'wrap'; el.innerHTML = `<div class="wp">${slides.map(() => '<i><b></b></i>').join('')}</div><button class="wx" aria-label="Close" data-act="close">×</button><div class="wst">${slides.join('')}</div>`;
  document.body.appendChild(el); document.body.classList.add('wrapping');
  WRAP = { el, d, n: slides.length, i: -1, typer: null, period };
  const seg = [...el.querySelectorAll('.wp b')];
  const show = i => {
    if (i < 0) i = 0; if (i >= WRAP.n) return closeWrap();
    WRAP.i = i; clearInterval(WRAP.typer);
    el.querySelectorAll('.ws').forEach((s, k) => s.classList.toggle('on', k === i));
    seg.forEach((b, k) => { b.style.animation = 'none'; b.style.width = k < i ? '100%' : '0'; b.classList.remove('run'); });
    void seg[i].offsetWidth; seg[i].style.animation = ''; seg[i].classList.add('run');
    const s = el.querySelectorAll('.ws')[i];
    s.querySelectorAll('[data-count]').forEach(n => countTo(n));
    s.querySelectorAll('[data-type]').forEach(p => typeInto(p));
  };
  WRAP.show = show;
  seg.forEach(b => b.addEventListener('animationend', () => { if (WRAP && b.classList.contains('run')) show(WRAP.i + 1); }));
  let downAt = 0;
  el.addEventListener('pointerdown', () => { downAt = Date.now(); el.classList.add('hold'); });
  el.addEventListener('pointerup', e => {
    el.classList.remove('hold'); const t = e.target.closest('[data-act]'); if (t) return wrapAct(t.dataset.act);
    if (Date.now() - downAt < 260 && WRAP) show(WRAP.i + (e.clientX < innerWidth * .38 ? -1 : 1));           // left edge: back, anywhere else: next
  });
  el.addEventListener('pointercancel', () => el.classList.remove('hold'));
  show(0);
}
function closeWrap(quiet) { if (!WRAP) return; clearInterval(WRAP.typer); WRAP.el.remove(); WRAP = null; document.body.classList.remove('wrapping'); }
function wrapAct(a) {
  if (!WRAP) return;
  if (a === 'close') return closeWrap();
  if (a === 'replay') return WRAP.show(0);
  if (a === 'save') return wrapImage(WRAP.d);
  if (a === 'week' || a === 'month') return openWrap(a);
}
window.openWrap = openWrap;
window.finoraBackWrap = () => { if (WRAP) { closeWrap(); return true; } return false; };
function countTo(n) {
  const to = +n.dataset.count || 0, suf = n.dataset.suffix || '', money = !n.closest('.bars3') && /₹/.test(n.textContent) || n.classList.contains('num') || n.closest('.two3'), t0 = performance.now(), dur = 1000;
  const f = now => { const k = Math.min((now - t0) / dur, 1), v = to * (1 - Math.pow(1 - k, 3)); n.textContent = (money ? inr(Math.round(v)) : Math.round(v).toLocaleString('en-IN')) + suf; if (k < 1 && WRAP) requestAnimationFrame(f); }; requestAnimationFrame(f);
}
function typeInto(p) {
  const txt = p.dataset.type; p.textContent = ''; let i = 0;
  WRAP.typer = setInterval(() => { p.textContent = txt.slice(0, ++i); if (i >= txt.length) clearInterval(WRAP && WRAP.typer); }, 26);
}
/* a shareable picture of the verdict, saved to Downloads */
function wrapImage(d) {
  const c = document.createElement('canvas'); c.width = 1080; c.height = 1920; const x = c.getContext('2d');
  const g = x.createLinearGradient(0, 0, 0, 1920); g.addColorStop(0, '#0B0C0E'); g.addColorStop(1, '#17191D'); x.fillStyle = g; x.fillRect(0, 0, 1080, 1920);
  const glow = x.createRadialGradient(900, 160, 10, 900, 160, 700); glow.addColorStop(0, 'rgba(212,242,92,.35)'); glow.addColorStop(1, 'rgba(212,242,92,0)'); x.fillStyle = glow; x.fillRect(0, 0, 1080, 1920);
  const ff = 'Inter, system-ui, sans-serif', wrapText = (t, px, y, w, lh) => { const words = t.split(' '); let l = ''; for (const wd of words) { const tt = l + wd + ' '; if (x.measureText(tt).width > w && l) { x.fillText(l, px, y); l = wd + ' '; y += lh; } else l = tt; } x.fillText(l, px, y); return y + lh; };
  x.fillStyle = '#D4F25C'; x.font = `700 40px ${ff}`; x.fillText(`MY ${d.period === 'month' ? 'MONTH' : 'WEEK'}, WRAPPED`, 90, 190);
  x.fillStyle = '#9A9DA3'; x.font = `500 40px ${ff}`; x.fillText(d.label, 90, 250);
  x.fillStyle = '#F3F3F1'; x.font = `700 190px ${ff}`; x.fillText(inr(d.total), 90, 520);
  x.fillStyle = '#9A9DA3'; x.font = `500 44px ${ff}`; x.fillText(`${d.count} payments${d.top_cat ? ' · most on ' + d.top_cat.name : ''}`, 90, 600);
  x.fillStyle = '#D4F25C'; x.font = `700 118px ${ff}`; let y = wrapText(d.cards.verdict.title, 90, 900, 900, 134);
  x.fillStyle = '#F3F3F1'; x.font = `500 52px ${ff}`; y = wrapText(roastOn() ? d.cards.total.roast : d.cards.total.fact, 90, y + 40, 900, 72);
  x.fillStyle = '#9A9DA3'; x.font = `500 44px ${ff}`; wrapText(roastOn() ? d.cards.verdict.roast : d.cards.verdict.fact, 90, y + 50, 900, 62);
  x.fillStyle = '#3DD6A5'; x.beginPath(); x.arc(110, 1780, 18, 0, 7); x.fill(); x.fillStyle = '#F3F3F1'; x.font = `700 48px ${ff}`; x.fillText('Finora', 150, 1796); x.fillStyle = '#9A9DA3'; x.font = `500 34px ${ff}`; x.fillText('private money tracker, only on my phone', 90, 1850);
  try { FinoraApp.saveFile(`finora-wrap-${new Date().toISOString().slice(0, 10)}.png`, 'image/png', c.toDataURL('image/png').split(',')[1]); } catch (e) { toast('Could not save the image'); }
}
