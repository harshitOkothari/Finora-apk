/* Finora views part 2: cards, people (lend with interest), reminders, invest, settings, upgrade, phone setup, navigation */
const INV_KINDS = [['stocks', 'Stocks'], ['mf', 'Mutual fund'], ['sip', 'SIP'], ['gold', 'Gold'], ['fd', 'FD / Savings'], ['crypto', 'Crypto'], ['other', 'Other']];

/* ----- Cards ----- */
async function cardsView() {
  cards = await api('/cards');
  const cr = cards.filter(c => c.kind === 'credit'), sum = (l, k) => l.reduce((a, c) => a + (c[k] || 0), 0);
  const tileC = c => `<div class="cxw">${cardFace(c, `cardDetail(${c.id})`)}${c.due_date ? `<p class="cx-due ${c.days_left <= 5 && c.outstanding ? 'warn' : 'mu'}">Bill due ${dmy(c.due_date)} · ${when(c.days_left)}</p>` : ''}</div>`;
  return `<header class="top l"><h1>Cards</h1><button class="chip" onclick="cardSheet()">${ic('plus', 14)} Add</button></header>
  ${cr.length ? `<section class="card hero"><span class="hm">Credit cards: spent this month</span><div class="big" data-n="${sum(cr, 'month_spent')}">${inr(sum(cr, 'month_spent'))}</div>
    <div class="grid3"><span>Outstanding<b>${inr(sum(cr, 'outstanding'))}</b></span><span>Available<b>${inr(sum(cr, 'available'))}</b></span><span>Cards<b>${cr.length}</b></span></div></section>` : ''}
  ${cards.map(tileC).join('') || `<div class="empty">${logo(40, false)}<p style="margin-top:6px">Add a card to track limits and bill dates.<br>You can also just save payments without one.</p></div>`}<button class="btn" onclick="cardSheet()">Add card</button>`;
}
/* A payment card that looks like one: chip, number, name, and the three figures that matter. */
function cardFace(c, onclick) {
  const credit = c.kind === 'credit', tone = credit ? ['ink', 'slate', 'plum'][c.id % 3] : 'moss', used = credit && c.credit_limit ? Math.min(pct(c.outstanding, c.credit_limit), 100) : 0;
  return `<${onclick ? 'button type="button"' : 'div'} class="pcx t-${tone}" ${onclick ? `onclick="${onclick}"` : ''}>
    <span class="cx-top"><b>${esc(c.name)}</b><span class="cx-kind">${credit ? 'Credit' : 'Debit'}</span></span>
    <span class="cx-mid"><i class="cx-chip"></i><svg class="cx-nfc" width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"><path d="M8 7c2 3 2 7 0 10M12 5c3 4 3 10 0 14M16 3c4 5 4 13 0 18"/></svg></span>
    <span class="cx-num">••••&nbsp;&nbsp;••••&nbsp;&nbsp;••••&nbsp;&nbsp;${esc(c.last4 || '••••')}</span>
    <span class="cx-fig"><span><small>This month</small><b>${inr(c.month_spent)}</b></span>${credit ? `<span><small>Outstanding</small><b>${inr(c.outstanding)}</b></span><span><small>Available</small><b>${c.available === null ? '—' : inr(c.available)}</b></span>` : ''}</span>
    ${credit && c.credit_limit ? `<span class="cx-use"><i style="width:${used}%"></i></span>` : ''}
  </${onclick ? 'button' : 'div'}>`;
}
function cardSheet(c = null, kind = 'credit') {
  const k = c ? c.kind : kind;
  openSheet(`<h3>${c ? 'Edit card' : 'Add card'}</h3><label>Card name</label><input id="c-name" value="${esc(c ? c.name : '')}" placeholder="e.g. Salary account card" maxlength="40" autocomplete="off">
    <label>Type</label>${seg('c-kind', [['credit', 'Credit'], ['debit', 'Debit']], k)}
    <label>Last 4 digits (matches your bank SMS)</label><input id="c-l4" class="digits" inputmode="numeric" maxlength="4" placeholder="1234" value="${esc(c ? c.last4 : '')}" autocomplete="off">
    <div id="c-cw"><label>Credit limit (₹)</label>${amtField('c-lim', c ? c.credit_limit : '')}<label>Next bill due date</label>${dateInp('c-due', c ? c.due_date || '' : '', 'today')}
      <p class="hint">Type it like 25/12/2026. We remind you before this date, every month.</p></div>
    <button class="btn" id="c-ok" data-ok>Save</button>${c ? `<button class="btn danger" onclick="delCard(${c.id})">Remove card</button>` : ''}`);
  const sync = () => { $('#c-cw').style.display = segVal('c-kind') === 'credit' ? '' : 'none'; }; $('#c-kind').addEventListener('change', sync); sync();
  $('#c-ok').onclick = async () => { try { const kind = segVal('c-kind'), name = $('#c-name').value.trim(), l4 = $('#c-l4').value;
    if (!name) throw new Error('Give the card a name'); if (l4 && l4.length !== 4) throw new Error('Last 4 digits: exactly 4 numbers');
    const due = kind === 'credit' ? dateOf('c-due', false) : null;
    await api(c ? '/cards/' + c.id : '/cards', { method: 'POST', body: { name, kind, last4: l4, credit_limit: kind === 'credit' ? num('c-lim') : 0, due_date: due } });
    closeSheet(); toast('Card saved ✓'); cards = await api('/cards'); render(); } catch (e) { toast(e.message); } };
}
const delCard = id => ask('Remove this card? Its payments stay, just unlinked.', 'Remove', async () => { await api('/cards/' + id, { method: 'DELETE' }); closeSheet(); render(); });
async function cardDetail(id) {
  const [c, pay, tx] = await Promise.all([api('/cards').then(l => l.find(x => x.id === id)), api(`/cards/${id}/payments`), api(`/transactions?card_id=${id}&limit=8`)]); if (!c) return;
  openSheet(`<div class="row" style="margin-bottom:14px"><h3 style="margin:0">Card details</h3><button class="chip" onclick="cardSheet(${JSON.stringify(c).replace(/"/g, '&quot;')})">${ic('edit', 14)} Edit</button></div>
    ${cardFace(c)}
    ${c.due_date ? `<p class="mu">Next due: <b style="color:var(--tx)">${longDate(c.due_date)}</b> · ${when(c.days_left)}</p>` : ''}
    <button class="btn" onclick="payCard(${id},${Math.round(c.outstanding)})">Record bill payment</button>
    <button class="btn ghost" onclick="reminderSheet({title:'${esc(c.name).replace(/'/g, '')} bill',amount:${Math.round(c.outstanding)}})">${ic('clock', 16)} Remind me</button>
    <h4>Payment history</h4>${pay.map(p => `<div class="kv"><span>${longDate(p.paid_on)}</span><span class="pos">${inr(p.amount)}</span></div>`).join('') || '<p class="mu">No payments yet</p>'}
    <h4>Recent spends</h4>${tx.map((x, i) => txRow(x, i === 0)).join('') || '<p class="mu">Nothing yet</p>'}`);
}
const payCard = (id, out) => formSheet('Record bill payment', [{ k: 'amount', l: 'Amount', t: 'money', v: out || '' }, { k: 'paid_on', l: 'Paid on', t: 'date', v: today(), req: true }], d => api(`/cards/${id}/payments`, { method: 'POST', body: d }));

/* ----- Reminders ----- */
function reminderSheet(pre = {}) {
  openSheet(`<h3>${ic('clock', 18)} New reminder</h3><label>Remind me about</label><input id="r-title" value="${esc(pre.title || '')}" placeholder="e.g. Pay rent, collect from a friend" maxlength="80" autocomplete="off">
    <label>Amount (optional)</label>${amtField('r-amt', pre.amount || '')}<label>On which date</label>${dateInp('r-date', pre.date || '', 'today')}
    <p class="hint" style="margin-top:8px">We show it on Home and email you ${ME.remind_days || 3} day(s) before, 1 day before and on the day.</p><button class="btn" id="r-ok" data-ok>Set reminder</button>`);
  $('#r-ok').onclick = async () => { try { const title = $('#r-title').value.trim(); if (!title) throw new Error('What should we remind you about?'); const d = dateOf('r-date', true, 'date');
    await api('/reminders', { method: 'POST', body: { title, remind_on: d, amount: num('r-amt') } }); closeSheet(); toast('Reminder set ⏰'); render(); } catch (e) { toast(e.message); } };
}
async function alertsSheet() {
  const [al, rem] = await Promise.all([api('/alerts'), api('/reminders')]); ALERTS = al; const later = rem.filter(r => !al.some(a => a.kind === 'custom' && a.ref === r.id));
  openSheet(`<div class="row"><h3 style="margin:0">Reminders</h3><button class="chip" onclick="reminderSheet()">${ic('plus', 14)} New</button></div><div class="alerts" style="margin-top:14px">${al.map(alertRow).join('') || `<div class="empty">${logo(40, false)}<p style="margin-top:6px">Nothing due soon. Enjoy</p></div>`}</div>
    ${later.length ? `<h4>Later</h4>${later.map(r => `<div class="kv"><span>${esc(r.title)}<p class="mu sm">${dmy(r.remind_on)}</p></span><button class="chip" onclick="doneRem(${r.id})">Done</button></div>`).join('')}` : ''}
    ${al.filter(a => a.kind === 'custom').length ? `<h4>Mark done</h4>${al.filter(a => a.kind === 'custom').map(a => `<div class="kv"><span>${esc(a.title)}</span><button class="chip" onclick="doneRem(${a.ref})">${ic('check', 14)} Done</button></div>`).join('')}` : ''}`);
}
const doneRem = async id => { await api(`/reminders/${id}/done`, { method: 'POST' }); closeSheet(); toast('Done ✓'); render(); };

/* ----- People: lend (with interest), send, split, repay ----- */
async function peopleView() {
  PPL = await api('/people');
  const recv = PPL.filter(p => p.balance > 0).reduce((a, p) => a + p.balance, 0), pay = PPL.filter(p => p.balance < 0).reduce((a, p) => a - p.balance, 0), intr = PPL.filter(p => p.balance > 0).reduce((a, p) => a + p.interest, 0);
  return `<header class="top l"><h1>People</h1></header>
  <section class="card hero"><div class="two2"><div><span class="hm">To receive</span><div class="big" style="font-size:30px">${inr(recv)}</div>${intr > 0.5 ? `<span class="hm sm">incl. ${inr(intr)} interest</span>` : ''}</div><div><span class="hm">To pay</span><div class="big" style="font-size:30px">${inr(pay)}</div></div></div></section>
  <div class="two2" style="margin-bottom:14px"><button class="btn lime small g" onclick="lendSheet()">${ic('lend', 17)} Lend money</button><button class="btn ghost small g" onclick="txSheet({is_send:true})">${ic('send', 17)} Just sent</button></div>
  ${[...PPL].sort((a, b) => Math.abs(b.balance) - Math.abs(a.balance)).map(p => { const st = Math.abs(p.balance) < .5, dd = p.due && !st ? daysFrom(p.due) : null;
    return `<button class="card pcard" onclick="personSheet(${p.id})"><div class="row"><div><div class="ic" style="width:42px;height:42px;background:var(--card2)">${esc(p.name[0]).toUpperCase()}</div><div style="min-width:0"><b>${esc(p.name)}</b><p class="mu sm">${p.emi_next && !st ? `<span class="${daysFrom(p.emi_next) <= 1 ? 'neg' : 'warn'}">${inr(p.emi)} due ${when(daysFrom(p.emi_next))}</span>` : dd !== null ? `<span class="${dd <= 1 ? 'neg' : 'warn'}">Due ${when(dd)}</span>` : p.last ? fmtDate(p.last) : ''}</p></div></div>
      <div style="text-align:right"><b class="${st ? 'mu' : p.balance > 0 ? 'pos' : 'neg'}">${st ? 'Settled ✓' : inr(Math.abs(p.balance))}</b><p class="mu sm">${st ? '' : p.balance > 0 ? 'owes you' : 'you owe'}${p.interest > 0.5 && !st ? ` · ${inr(p.interest)} interest` : ''}</p></div></div></button>`; }).join('') || `<div class="empty">${logo(40, false)}<p style="margin-top:6px">No one yet. Lend money or split a bill<br>and it shows up here.</p></div>`}`;
}
/* repayment plan maths (preview only; the server does the real accounting). Monthly instalments, interest on what is still owed. */
function planMath(P, rate, unit, E) {
  const r = rate ? (unit === 'month' ? rate / 100 : rate / 100 / 12) : 0; if (!(E > 0) || !(P > 0)) return null;
  if (r === 0) return { n: Math.ceil(P / E), total: P, interest: 0 };
  if (E <= P * r) return { never: true };
  let bal = P, paid = 0, n = 0; while (bal > 0.5 && n < 600) { const i = bal * r, pay = Math.min(E, bal + i); bal = bal + i - pay; paid += pay; n++; }
  return { n, total: paid, interest: paid - P };
}
const addMonthsIso = (iso, k) => { const d = new Date(iso + 'T00:00'), day = d.getDate(); d.setDate(1); d.setMonth(d.getMonth() + k); d.setDate(Math.min(day, new Date(d.getFullYear(), d.getMonth() + 1, 0).getDate())); return d.toLocaleDateString('en-CA'); };
const swOn = k => { const b = document.querySelector(`[data-sw="${k}"]`); return !!b && b.classList.contains('on'); };
/* Phone field: country code and number sit in separate boxes, with the person's name above them. */
const CCS = ['971', '880', '977', '91', '44', '61', '65', '92', '94', '49', '33', '81', '86', '1'];
function splitPhone(full) {
  let s = String(full || '').replace(/[^\d+]/g, ''), plus = s.startsWith('+'); s = s.replace(/\D/g, '');
  if (!s) return { cc: '+91', no: '' };
  if (plus) { const c = CCS.find(k => s.startsWith(k) && s.length - k.length >= 6); return c ? { cc: '+' + c, no: s.slice(c.length) } : { cc: '+91', no: s }; }
  if (s.length === 12 && s.startsWith('91')) return { cc: '+91', no: s.slice(2) };
  if (s.length === 11 && s.startsWith('0')) return { cc: '+91', no: s.slice(1) };
  return { cc: '+91', no: s };
}
const phoneField = (id, full, name) => { const x = splitPhone(full);
  return `<div class="phf"><div class="phn" id="${id}-nm" ${name ? '' : 'style="display:none"'}><span class="ic" style="width:26px;height:26px;border-radius:9px;font-size:12px;background:var(--card2)">${esc((name || '?')[0]).toUpperCase()}</span><b>${esc(name || '')}</b></div>
    <div class="phr"><input id="${id}-cc" class="cc" inputmode="tel" maxlength="5" value="${esc(x.cc)}" aria-label="Country code" autocomplete="off"><input id="${id}" class="no" inputmode="tel" maxlength="14" value="${esc(x.no)}" placeholder="98765 43210" autocomplete="off"></div></div>`; };
const phoneVal = id => { const n = ($('#' + id).value || '').replace(/\D/g, ''); if (!n) return ''; const c = ($('#' + id + '-cc').value || '+91').replace(/\D/g, '') || '91'; return '+' + c + n; };
const setPhone = (id, full, name) => { const x = splitPhone(full), n = $('#' + id); if (!n) return; n.value = x.no; $('#' + id + '-cc').value = x.cc;
  const nm = $('#' + id + '-nm'); if (nm && name !== undefined) { nm.style.display = name ? '' : 'none'; nm.querySelector('b').textContent = name; nm.querySelector('.ic').textContent = (name || '?')[0].toUpperCase(); } };
/* Contacts: start typing a name and your contacts appear; choosing one brings the phone number along, so reminders can be sent without typing it. */
let CONTACT_TARGET = null;
function contactPicker(nameId, phoneId) {
  const inp = $('#' + nameId); if (!inp) return;
  const box = document.createElement('div'); box.className = 'sugg'; inp.insertAdjacentElement('afterend', box);
  const link = document.createElement('button'); link.type = 'button'; link.className = 'lnk pickc'; link.textContent = 'Pick from contacts'; box.insertAdjacentElement('afterend', link);
  link.onclick = () => { CONTACT_TARGET = { nameId, phoneId }; FinoraApp.pickContact(); };
  const show = list => { box._list = list; box.innerHTML = list.map((c, i) => `<button type="button" data-i="${i}"><b>${esc(c.name)}</b><span>${esc(c.phone)}</span></button>`).join(''); box.style.display = list.length ? 'block' : 'none'; };
  let t;
  inp.addEventListener('input', () => {
    clearTimeout(t); inp.dataset.phone = ''; const q = inp.value.trim(); if (q.length < 2) return show([]);
    t = setTimeout(() => {
      if (!FinoraApp.contactsEnabled()) { box._list = []; box.innerHTML = '<button type="button" data-allow="1"><b>Show matching contacts</b><span>Allow</span></button>'; box.style.display = 'block'; return; }
      try { show(JSON.parse(FinoraApp.searchContacts(q))); } catch (e) { show([]); }
    }, 140);
  });
  box.addEventListener('click', e => {
    const b = e.target.closest('button'); if (!b) return;
    if (b.dataset.allow) { box.style.display = 'none'; CONTACT_TARGET = { nameId, phoneId, retry: true }; return FinoraApp.enableContacts(); }
    const c = box._list[+b.dataset.i]; inp.value = c.name; inp.dataset.phone = c.phone; if (phoneId && $('#' + phoneId)) setPhone(phoneId, c.phone, c.name); show([]);
    const next = $('#l-amt'); if (next && nameId === 'l-name') next.focus();
  });
}
window.onContactPicked = (name, phone) => {
  const t = CONTACT_TARGET; if (!t) return;
  const n = $('#' + t.nameId), ph = t.phoneId && $('#' + t.phoneId);
  if (n && t.nameId !== t.phoneId) n.value = name;                                      // lend sheet: the name field gets the name, the number field gets the number
  if (ph) setPhone(t.phoneId, phone, name);                                             // code and number go to their own boxes, the name shows above
  toast(`${name}: number added`);
};
const lendPick = b => { $('#l-name').value = b.dataset.n; const q = PPL.find(x => x.name === b.dataset.n); setPhone('l-ph', q && q.phone ? q.phone : '', q ? q.name : b.dataset.n); $('#l-amt').focus(); };
const TONE_OPTS = [['friend', 'Friend'], ['pro', 'Professional'], ['firm', 'Strict'], ['auto', 'Smart']];
const EVERY_OPTS = [['h1', '1 hr'], ['h2', '2 hr'], ['h3', '3 hr'], ['h4', '4 hr'], ['d1', 'Daily'], ['d2', '2 days'], ['d3', '3 days'], ['d4', '4 days'], ['d7', 'Weekly'], ['d15', '15 days'], ['d30', 'Monthly'], ['d0', 'Near due']];
const everyVal = (hours, days) => hours ? 'h' + hours : 'd' + (days || 0);
const everyBody = id => { const k = segVal(id) || 'd7'; return k[0] === 'h' ? { hours: +k.slice(1), every: 0 } : { hours: 0, every: +k.slice(1) }; };
const TONE_HINT = '<p class="hint">Friend: casual. Professional: polite and formal. Strict: firm. Smart: friendly while on time, professional when late, strict when very late.</p>';
function lendSheet(pid = null) {
  const p = pid ? PPL.find(x => x.id === pid) : null;
  openSheet(`<h3>Lend money</h3><label>Who</label><input id="l-name" value="${esc(p ? p.name : '')}" placeholder="Name" maxlength="40" autocomplete="off">
    ${PPL.length && !p ? `<div class="chips">${PPL.map(q => `<button type="button" data-n="${esc(q.name)}" onclick="lendPick(this)">${esc(q.name)}</button>`).join('')}</div>` : ''}
    <label>Amount</label>${amtField('l-amt', '')}${amtChips('l-amt')}<label>Lent on</label>${dateField('l-date', today(), false)}
    <div id="l-duew"><label>They will pay back by (optional)</label>${dateInp('l-due', '', 'today')}</div>
    <div style="margin-top:12px"><div class="swrow" style="border-top:1px solid var(--line)"><span><b>Monthly payments</b><p>They pay a fixed amount every month. We remind you each month.</p></span>${sw('l-emi', false)}</div>
      <div id="l-emiw" style="display:none"><label>They pay each month (₹)</label>${amtField('l-pm', '')}<label>First payment on</label>${dateInp('l-first', '', 'today')}</div>
      <div class="swrow"><span><b>Charge interest</b><p>Simple interest on what is still unpaid.</p></span>${sw('l-int', false)}</div>
      <div id="l-intw" style="display:none"><label>Interest rate (%)</label><input id="l-rate" inputmode="decimal" placeholder="e.g. 2" maxlength="5" autocomplete="off"><div style="margin-top:8px">${seg('l-unit', [['month', '% per month'], ['year', '% per year']], 'month')}</div></div></div>
      <div class="swrow"><span><b>Remind them by SMS</b><p>Finora texts them by itself, so you never have to ask.</p></span>${sw('l-rem', !!(p && p.auto_remind))}</div>
      <div id="l-remw" style="display:none"><label>Their number</label>${phoneField('l-ph', p ? p.phone || '' : '', p ? p.name : '')}
        <label>Remind every</label>${seg('l-every', EVERY_OPTS, p && p.auto_remind ? everyVal(p.remind_hours, p.remind_every) : 'd7')}<p class="hint">Hourly texts are never sent between 9 pm and 8 am.</p>
        <label>Tone of the message</label>${seg('l-tone', TONE_OPTS, (p && p.remind_tone && p.remind_tone !== 'custom' ? p.remind_tone : ME.remind_tone && ME.remind_tone !== 'custom' ? ME.remind_tone : 'pro'))}
        ${TONE_HINT}</div></div>
    <div class="prev" id="l-prev" style="display:none"></div><button class="btn" id="l-ok" data-ok>Save</button>`);
  const calc = () => { if (!$('#l-emiw')) return;          // the sheet was closed: nothing to update
    const emi = swOn('l-emi'), int = swOn('l-int'); $('#l-emiw').style.display = emi ? '' : 'none'; $('#l-intw').style.display = int ? '' : 'none'; $('#l-duew').style.display = emi ? 'none' : '';
    const a = num('l-amt'), r = int ? parseFloat($('#l-rate').value) || 0 : 0, unit = segVal('l-unit'), pv = $('#l-prev'), show = h => { pv.style.display = h ? '' : 'none'; pv.innerHTML = h || ''; };
    if (emi) { const E = num('l-pm'), f = dtState('l-first'); if (!a || !E) return show(''); const m = planMath(a, r, unit, E);
      if (!m) return show(''); if (m.never) return show(`${inr(E)} a month is less than the interest alone, so it would never clear. Raise the monthly amount.`);
      return show(`About <b>${m.n} month${m.n > 1 ? 's' : ''}</b> of ${inr(E)}${f.iso ? `, last one around <b>${dmy(addMonthsIso(f.iso, m.n - 1))}</b>` : ''}. They repay about <b>${inr(m.total)}</b>${m.interest > 0.5 ? ` (${inr(m.interest)} interest)` : ''}.`); }
    const ds = dtState('l-due'); if (!int || !a || !r || !ds.iso) return show('');
    const days = Math.max(Math.round((new Date(ds.iso) - new Date($('#l-date').dataset.v.slice(0, 10))) / 864e5), 0), i = a * r / 100 * (unit === 'month' ? days / 30 : days / 365);
    show(`If paid on <b>${dmy(ds.iso)}</b>: ${inr(a)} + ${inr(i)} interest = <b>${inr(a + i)}</b>`); };
  SWFN['l-emi'] = SWFN['l-int'] = () => setTimeout(calc, 0);
  $('#l-name').addEventListener('input', () => { const n = $('#l-name').value.trim(); if ($('#l-ph-nm')) setPhone('l-ph', phoneVal('l-ph'), n); });
  SWFN['l-rem'] = on => { $('#l-remw').style.display = on ? '' : 'none'; if (on && !FinoraApp.autoSendEnabled() && FinoraApp.enableAutoSend() === 'asked') toast('Allow “Send SMS” so Finora can text them'); };
  if (p && p.auto_remind) $('#l-remw').style.display = '';
  ['input', 'change', 'click'].forEach(ev => $('#sheet').addEventListener(ev, () => setTimeout(calc, 0))); calc();
  if (!p) contactPicker('l-name', 'l-ph');
  $('#l-ok').onclick = async () => { try { const person = $('#l-name').value.trim(), amount = num('l-amt'); if (!person) throw new Error('Who did you lend to?'); if (!(amount > 0)) throw new Error('Enter an amount');
    const emiOn = swOn('l-emi'), intOn = swOn('l-int'), rate = intOn ? parseFloat($('#l-rate').value) || 0 : 0; if (intOn && !rate) throw new Error('Enter the interest rate');
    const emi = emiOn ? num('l-pm') : 0; if (emiOn && !(emi > 0)) throw new Error('Enter the monthly amount');
    const first = emiOn ? dateOf('l-first', true, 'date of the first payment') : null, due = emiOn ? null : dateOf('l-due', false);
    const rem = swOn('l-rem'), ph = phoneVal('l-ph'); if (rem && !ph) throw new Error('Add their number so Finora can text them');
    await api('/ledger', { method: 'POST', body: { person, phone: ph, auto: rem, ...everyBody('l-every'), tone: segVal('l-tone'), kind: 'lent', amount, date: $('#l-date').dataset.v.slice(0, 10), due, rate, rate_unit: segVal('l-unit'), emi, emi_first: first } });
    closeSheet(); toast(first ? `Saved. We will remind you before each payment` : due ? `Saved. We will remind you before ${dmy(due)}` : 'Saved'); render(); } catch (e) { toast(e.message); } };
}
async function personSheet(id) {
  PPL = PPL.length ? await api('/people') : await api('/people'); const p = PPL.find(x => x.id === id), l = await api(`/people/${id}/ledger`), st = Math.abs(p.balance) < .5;
  openSheet(`<div class="c"><div class="sheet-hd"><div class="ic" style="width:52px;height:52px;font-size:20px;background:var(--card2)">${esc(p.name[0]).toUpperCase()}</div></div><h2 style="margin-top:8px">${esc(p.name)}</h2>
    <div class="big ${st ? '' : p.balance > 0 ? 'pos' : 'neg'}" style="font-size:36px">${st ? 'Settled ✓' : inr(Math.abs(p.balance))}</div><p class="mu">${st ? '' : p.balance > 0 ? 'owes you' : 'you owe'}</p></div>
    ${p.interest > 0.5 && !st ? `<div class="grid3" style="grid-template-columns:1fr 1fr"><span>Principal<b>${inr(p.principal)}</b></span><span>Interest so far<b>${inr(p.interest)}</b></span></div>` : ''}
    ${p.emi_next && !st ? `<p class="mu c">Monthly payment <b style="color:var(--tx)">${inr(p.emi)}</b> · next on <b style="color:var(--tx)">${dmy(p.emi_next)}</b> (${when(daysFrom(p.emi_next))})</p>` : p.due && !st ? `<p class="mu c">Promised by <b style="color:var(--tx)">${dmy(p.due)}</b> · ${when(daysFrom(p.due))}</p>` : ''}
    <div class="acts">${p.emi_next && !st ? `<button class="btn lime" onclick="entrySheet(${id},'received',${Math.min(p.emi, p.balance)})">Got this month’s ${inr(p.emi)}</button>` : ''}<button class="btn ${p.emi_next && !st ? 'ghost' : 'lime'}" onclick="entrySheet(${id},'received',${Math.max(p.balance, 0)})">${p.emi_next && !st ? 'They paid all' : 'They paid'}</button><button class="btn ghost" onclick="lendSheet(${id})">Lend more</button>
      ${p.balance > 0.5 ? `<button class="btn ghost" onclick="reminderSheet({title:'${esc(p.name).replace(/'/g, '')} to pay back',amount:${Math.round(p.balance)},date:'${p.due || ''}'})">${ic('clock', 16)} Remind me</button><button class="btn ghost" onclick="remindPersonSheet(${id})">${ic('send', 16)} Message ${esc(p.name.split(' ')[0])}</button>` : ''}</div>
    <h4>History</h4>${l.map(e => `<div class="tx first" style="border-top:1px solid var(--line)"><div style="flex:1"><p>${{ lent: 'I lent', received: 'They paid me', borrowed: 'I borrowed', paid_back: 'I paid back', split: 'Split share' }[e.kind]}${e.rate ? ` <span class="badge">${e.rate}% / ${e.rate_unit}</span>` : ''}${e.emi ? ` <span class="badge">${inr(e.emi)} / month</span>` : ''}</p><p class="mu sm">${longDate(e.date)}${e.due ? ' · due ' + dmy(e.due) : ''}${e.note ? ' · ' + esc(e.note) : ''}</p></div>
      <b class="${OUT.includes(e.kind) ? 'neg' : 'pos'}">${OUT.includes(e.kind) ? '−' : '+'} ${inr(e.amount)}</b><button class="ib" onclick="delEntry(${e.id})" aria-label="Delete">${ic('trash', 16)}</button></div>`).join('')}`);
}
/* Reminders for one person: phone, on/off, how often, interest, and the message. Sent from your SIM or opened in your messages app. */
const oweLine = m => `<div class="owe-box"><span class="mu sm">Right now they owe</span><br><b>${inr(m.principal)}</b> principal${m.interest > 0.005 ? ` + <b>${inr(m.interest)}</b> interest` : ''} = <b>${inr(m.total)}</b>${m.rate ? `<br><span class="mu sm">Interest: ${esc(m.rate)}, on the principal only</span>` : ''}</div>`;
async function remindPersonSheet(id) {
  const p = PPL.find(x => x.id === id), first = esc(p.name.split(' ')[0]); let m = await api(`/people/${id}/message`);
  const ago = iso => { if (!iso) return ''; const s = (Date.now() - new Date(iso).getTime()) / 1000; return s < 3600 ? Math.max(Math.round(s / 60), 1) + ' min ago' : s < 86400 ? Math.round(s / 3600) + ' hr ago' : Math.round(s / 86400) + ' days ago'; };
  openSheet(`<h3>Remind ${first}</h3><div id="rp-owe">${oweLine(m)}</div>${m.last_at ? `<p class="hint">Last text to ${first}: ${ago(m.last_at)}</p>` : ''}
    <label>Phone number</label>${phoneField('rp-ph', p.phone || '', p.name)}
    <button type="button" class="lnk pickc" id="rp-pick">Pick from contacts</button><p class="hint" id="rp-found" style="display:none"></p>
    <div class="swrow"><span><b>Remind ${first} automatically</b><p>Finora texts ${first} by itself. Turn it off any time, for ${first} only.</p></span>${sw('rpauto', !!p.auto_remind)}</div>
    <label>Tone of the message</label>${seg('rp-tone', TONE_OPTS, m.tone)}${TONE_HINT}
    <label>Send a message every</label>${seg('rp-every', EVERY_OPTS, everyVal(m.hours, m.every))}<p class="hint">Hourly texts are never sent between 9 pm and 8 am.</p>
    <label>Interest you charge ${first}</label>
    <input id="rp-rate" inputmode="decimal" value="${m.rate_value || ''}" placeholder="e.g. 9 (leave empty for none)" maxlength="5" autocomplete="off">
    <div style="margin-top:8px">${seg('rp-unit', [['year', '% per year'], ['month', '% per month']], m.rate_unit)}</div>
    <p class="hint">Charged on the amount you lent, from the day you lent it. It does not pile up on itself. It stops when the loan is paid. Every message shows the principal, the interest so far and the total.</p>
    <button type="button" class="btn ghost small g" id="rp-int" style="margin:8px 0">Apply interest</button>
    <label>Message</label><textarea id="rp-msg" rows="6" maxlength="320">${esc(m.text)}</textarea>
    <button class="btn" id="rp-send" data-ok>${ic('send', 18)} Send now</button><p class="hint mt">Change the message every reminder uses in Settings, under Reminders to people.</p>`);
  CONTACT_TARGET = { nameId: 'rp-ph', phoneId: 'rp-ph' };
  $('#rp-pick').onclick = () => { CONTACT_TARGET = { nameId: 'rp-ph', phoneId: 'rp-ph' }; FinoraApp.pickContact(); };
  if (!p.phone && FinoraApp.contactsEnabled()) {          // the number can come from your contacts by itself
    try { const all = JSON.parse(FinoraApp.searchContacts(p.name)), hit = all.find(c => c.name.toLowerCase() === p.name.toLowerCase()) || (all.length === 1 ? all[0] : null);   // never guess between several people
      if (hit) { setPhone('rp-ph', hit.phone, hit.name); const f = $('#rp-found'); f.style.display = 'block'; f.textContent = `Found ${hit.name} in your contacts. Check the number, then save with Send now or the switch.`; } } catch (e) {}
  }
  const save = auto => api(`/people/${id}/contact`, { method: 'POST', body: { phone: phoneVal('rp-ph'), auto, ...everyBody('rp-every'), tone: segVal('rp-tone') } }).then(r => { p.phone = r.phone; p.auto_remind = r.auto ? 1 : 0; p.remind_every = r.every; p.remind_hours = r.hours; p.remind_tone = r.tone; p.phone = r.phone; return r; });
  const refresh = async () => { m = await api(`/people/${id}/message?tone=${segVal('rp-tone')}`); $('#rp-owe').innerHTML = oweLine(m); $('#rp-msg').value = m.text; };
  SWFN.rpauto = async on => {
    await save(on);
    if (on && !FinoraApp.autoSendEnabled()) { const r = FinoraApp.enableAutoSend(); if (r === 'asked') toast('Allow “Send SMS” so Finora can text them'); }
    toast(on ? `Finora will remind ${p.name.split(' ')[0]} automatically` : `No automatic reminders for ${p.name.split(' ')[0]}`);
  };
  $('#rp-tone').addEventListener('click', e => { if (e.target.closest('button')) setTimeout(async () => { try { await save(!!p.auto_remind); await refresh(); } catch (x) { toast(x.message); } }, 0); });
  $('#rp-every').addEventListener('click', e => { if (e.target.closest('button')) setTimeout(() => save(!!p.auto_remind).then(() => toast('Saved')).catch(x => toast(x.message)), 0); });
  $('#rp-int').onclick = async () => { try { const r = parseFloat($('#rp-rate').value) || 0; await api(`/people/${id}/interest`, { method: 'POST', body: { rate: r, unit: segVal('rp-unit') } }); await refresh(); toast(r ? `Interest set to ${r}% per ${segVal('rp-unit')}` : 'Interest removed'); } catch (e) { toast(e.message); } };
  $('#rp-send').onclick = async () => {
    const text = $('#rp-msg').value.trim(); if (text.length < 5) return toast('Write a message first');
    try { const r = await save(!!p.auto_remind); if (!r.phone) return toast('Add their phone number'); const how = FinoraApp.sendSms(r.phone, text);
      if (how === 'sent' || how === 'composer') { await api(`/people/${id}/sent`, { method: 'POST', body: {} }); }
      if (how === 'sent') { toast(`Message sent to ${p.name.split(' ')[0]}`); closeSheet(); } else if (how === 'composer') { toast('Your messages app is open. Press send.'); } else toast(how.replace(/^failed: ?/, '') || 'Could not send'); }
    catch (e) { toast(e.message); } };
}
const delEntry = lid => ask('Delete this entry?', 'Delete', async () => { await api('/ledger/' + lid, { method: 'DELETE' }); closeSheet(); toast('Deleted'); render(); });
function entrySheet(pid, kind = 'received', amt = '') {
  const p = PPL.find(x => x.id === pid);
  openSheet(`<h3>Add entry</h3><label>Person</label><input id="e-name" value="${esc(p ? p.name : '')}" placeholder="Name" maxlength="40" autocomplete="off">
    <label>What happened</label>${seg('e-kind', [['received', 'They paid me'], ['lent', 'I lent'], ['borrowed', 'I borrowed'], ['paid_back', 'I paid back']], kind)}
    <label>Amount</label>${amtField('e-amt', amt ? Math.round(amt) : '')}${amtChips('e-amt')}<label>When</label>${dateField('e-date', today(), false)}<label>Note</label><input id="e-note" placeholder="Optional" maxlength="100">
    <button class="btn" id="e-ok" data-ok>Save</button>`);
  $('#e-ok').onclick = async () => { const body = { person: $('#e-name').value.trim(), kind: segVal('e-kind'), amount: num('e-amt'), date: $('#e-date').dataset.v.slice(0, 10), note: $('#e-note').value.trim() };
    if (!body.person) return toast('Enter a name'); if (!(body.amount > 0)) return toast('Enter an amount');
    try { await api('/ledger', { method: 'POST', body }); closeSheet(); toast('Saved ✓'); render(); } catch (e) { toast(e.message); } };
}

/* ----- Invest ----- */
async function investView() {
  const l = await api('/investments'), ti = l.reduce((a, i) => a + i.invested, 0), tc = l.reduce((a, i) => a + i.current, 0), g = tc - ti, name = k => (INV_KINDS.find(x => x[0] === k) || [0, k])[1];
  const by = INV_KINDS.map(([k], n) => ({ k, n, v: l.filter(i => i.kind === k).reduce((a, i) => a + i.current, 0) })).filter(x => x.v > 0);
  return `<header class="top l"><h1>Invest</h1><button class="chip" onclick="investSheet()">${ic('plus', 14)} Add</button></header>
  <section class="card hero"><span class="hm">Current value</span><div class="big">${inr(tc)}</div><p class="hm">Invested ${inr(ti)} · ${g >= 0 ? '↑' : '↓'} ${inr(Math.abs(g))}${ti ? ` (${(g / ti * 100).toFixed(1)}%)` : ''}</p></section>
  ${by.length ? `<section class="card"><h3>Where it is invested</h3><div class="stack">${by.map(x => `<i style="flex:${x.v};background:${col(x.n)}"></i>`).join('')}</div><div class="legend" style="margin-top:12px">${by.map(x => `<p><span><i class="dot" style="background:${col(x.n)}"></i>${name(x.k)}</span><b>${pct(x.v, tc)}%</b></p>`).join('')}</div></section>` : ''}
  ${l.map(i => { const gg = i.current - i.invested; return `<button class="card" onclick='investSheet(${JSON.stringify(i).replace(/'/g, '&#39;')})'><div class="row"><div><b>${esc(i.name)}</b><p class="mu">${name(i.kind)} · Invested ${inr(i.invested)}</p></div><div style="text-align:right"><b>${inr(i.current)}</b><p class="${gg >= 0 ? 'pos' : 'neg'} sm">${gg >= 0 ? '+' : '−'}${inr(Math.abs(gg))}${i.invested ? ` (${(gg / i.invested * 100).toFixed(1)}%)` : ''}</p></div></div></button>`; }).join('') || `<div class="empty">${logo(40, false)}<p style="margin-top:6px">Track stocks, mutual funds, SIPs, gold and more.</p></div>`}
  <button class="btn" onclick="investSheet()">Add investment</button>`;
}
function investSheet(i = {}) {
  formSheet(i.id ? esc(i.name) : 'Add investment', [{ k: 'name', l: 'Name', v: i.name, ph: 'e.g. Index fund' }, { k: 'kind', l: 'Type', t: 'seg', opts: INV_KINDS, v: i.kind || 'stocks' }, { k: 'invested', l: 'Invested (₹)', t: 'money', v: i.invested }, { k: 'current', l: 'Current value (₹)', t: 'money', v: i.current }],
    d => api('/investments', { method: 'POST', body: { ...d, id: i.id || null, date: i.date || today() } }));
  if (i.id) $('#sheet').insertAdjacentHTML('beforeend', `<button class="btn danger" onclick="ask('Delete this investment?','Delete',async()=>{await api('/investments/${i.id}',{method:'DELETE'});closeSheet();render()})">Delete</button>`);
}

/* ----- phone setup. iPhone: Shortcuts. Samsung: Modes and Routines. Neither platform can install an automation silently, so the guide is short and exact. ----- */
function connectSheet() { connectNative(); }
const copyText = s => navigator.clipboard ? navigator.clipboard.writeText(s).then(() => toast('Copied ✓'), () => toast('Could not copy. Select the text instead.')) : toast('Could not copy. Select the text instead.');

/* ----- Settings ----- */
const MODES = ['light', 'dark', 'system'];
const setMode = k => { applyTheme(k); document.querySelectorAll('.modes button').forEach(b => b.classList.toggle('on', b.dataset.m === k)); };
const editName = () => formSheet('Your name', [{ k: 'name', l: 'Name', v: ME.name }], async d => { ME = await api('/settings', { method: 'POST', body: d }); });
const editPdfPw = () => formSheet('PDF password', [{ k: 'pdf_pw', l: 'Password to open reports (leave empty for none)', v: '', ph: 'At least 4 characters' }], async d => { if (d.pdf_pw && d.pdf_pw.length < 4) throw new Error('At least 4 characters'); ME = await api('/settings', { method: 'POST', body: d }); });
const addRec = () => formSheet('Recurring payment', [{ k: 'name', l: 'Name', ph: 'e.g. Subscription or EMI' }, { k: 'amount', l: 'Amount', t: 'money' }, { k: 'date', l: 'First date (repeats on this day every month)', t: 'date', req: true },
  { k: 'kind', l: 'Type', t: 'seg', opts: [['subscription', 'Subscription'], ['emi', 'EMI']], v: 'subscription' }, { k: 'method', l: 'Paid by', t: 'seg', opts: [['upi', 'UPI'], ['cash', 'Cash']], v: 'upi' }],
  d => { if (!d.name || !(d.amount > 0)) throw new Error('Enter a name and amount'); return api('/recurring', { method: 'POST', body: d }); });
const delRec = id => ask('Stop this recurring payment?', 'Stop', async () => { await api('/recurring/' + id, { method: 'DELETE' }); render(); });
const setRemind = async d => { try { ME = await api('/settings', { method: 'POST', body: { remind_days: d } }); nativeSession(); toast(`We will warn you ${d} day${d > 1 ? 's' : ''} before`); } catch (e) { toast(e.message); } };
const offerTest = kind => openPop(`<div class="dlg"><p><b>${kind === 'email' ? 'Email reminders are on.' : 'Alerts are on.'}</b><br><span class="mu">Send yourself a test to make sure it reaches you?</span></p><div class="two2"><button class="btn ghost" onclick="closePop()">Not now</button><button class="btn" onclick="closePop();${kind === 'email' ? 'testEmail' : 'testAlert'}()">Send test</button></div></div>`);
async function testEmail() { if (!ME.email_remind) return toast('Turn email reminders on first'); try { await api('/test-email', { method: 'POST' }); toast('Test email sent to ' + ME.email); } catch (e) { toast(e.message); } }
async function testAlert() {
  if (NATIVE()) { FinoraApp.notify('Finora', 'This is a test. Your alerts are working.'); return toast('Test alert sent'); }
  if (!('Notification' in window)) return toast('This browser cannot show alerts'); if (Notification.permission !== 'granted' || localStorage.getItem('notif_off')) return toast('Turn on alerts first');
  const o = { body: 'This is a test. Your alerts are working.', icon: '/icon-192.png', tag: 'finora-test' };
  try { const reg = navigator.serviceWorker && await navigator.serviceWorker.getRegistration(); reg ? await reg.showNotification('Finora', o) : new Notification('Finora', o); toast('Test alert sent'); } catch (e) { toast('Could not show the alert. Check your browser settings.'); } }
SWFN.email = async on => { ME = await api('/settings', { method: 'POST', body: { email_remind: on } }); toast(on ? 'Email reminders on' : 'Email reminders off'); if (on) setTimeout(() => offerTest('email'), 350); };
SWFN.notif = async on => { if (!('Notification' in window)) throw new Error('This browser cannot show alerts');
  if (on) { if (Notification.permission === 'default') await Notification.requestPermission(); if (Notification.permission !== 'granted') throw new Error('Alerts are blocked. Allow them in your browser’s site settings.'); localStorage.removeItem('notif_off'); toast('Alerts on'); setTimeout(() => offerTest('alert'), 350); }
  else { localStorage.setItem('notif_off', '1'); toast('Alerts off'); } };
SWFN.lock = () => { lockToggle(); };
SWFN.nsms = on => { if (on) FinoraApp.enableSms(); else FinoraApp.disableSms(); };           // when Android asks, the answer comes back through onFinoraNative
SWFN.nalerts = on => { if (on) FinoraApp.enableAlerts(); else FinoraApp.disableAlerts(); };
SWFN.nread = on => { if (on && FinoraApp.enableReadSms() === 'asked') toast('Allow “SMS” in the Android popup'); if (!on) toast('To remove it, turn off SMS permission in Android app settings'); };
SWFN.nbudget = on => FinoraApp.setSmartBudget(on);
SWFN.nweekly = on => FinoraApp.setSmartWeekly(on);
function routineGuide() {
  const step = (n, t) => `<div class="step-n"><b class="n">${n}</b><div>${t}</div></div>`;
  openSheet(`<h3>Samsung Modes and Routines</h3><p class="mu">When a bank message arrives, your routine opens Finora, and Finora saves the payment. Names of options can differ a little between One UI versions.</p>
    ${step(1, 'Turn on <b>Samsung Modes and Routines</b> above, and allow SMS when Android asks.')}
    <button type="button" class="btn ghost small g" style="margin:0 0 6px" onclick="if(!FinoraApp.openRoutines())toast('Modes and Routines was not found on this phone')">Open Modes and Routines</button>
    ${step(2, 'Open <b>Settings → Modes and Routines → Routines → +</b>.')}
    ${step(3, 'Under <b>If</b>, add <b>Notification received</b> (or <b>Message received</b>). Choose the <b>Messages</b> app and the word <b>debited</b>. Make another routine for <b>credited</b>, and one for <b>spent</b> or <b>paid</b>.')}
    ${step(4, 'Under <b>Then</b>, choose <b>Open app or do app action</b> → <b>Finora</b> → <b>Auto-add the latest bank message</b>.')}
    ${step(5, 'Save it, then press <b>Test the routine</b> here. The test looks at the last hour, shows what Finora can see, and saves any bank message it finds.')}
    <p class="hint mt">Routines cannot start from RCS chat messages, and they run only when the phone is unlocked or the app can open. If a routine ever misses a payment, automatic capture still catches it.</p>
    <button class="btn" onclick="closeSheet()">Done</button>`);
}
function widgetSheet() {
  const fold = (t, b) => `<div class="fold"><button type="button" onclick="this.parentNode.classList.toggle('open')">${t}${ic('chev', 14)}</button><div class="b">${b}</div></div>`;
  openSheet(`<h3>Quick add on your home screen</h3><p class="mu">Opens the small add card right over your home screen, so you never open the whole app.</p>
    <button class="btn lime" onclick="toast(FinoraApp.pinWidget() === 'asked' ? 'Confirm in the Android popup' : 'Touch and hold your home screen, tap Widgets, find Finora')">Add the widget</button>
    ${fold('Double press the side key (Samsung)', 'Settings → Advanced features → Side button → <b>Double press</b> → <b>Open app</b> → <b>Finora Quick</b>. Now two quick presses of the side key open the card from anywhere, even over your home screen.')}
    ${fold('Double tap the back of the phone (Pixel)', 'Settings → System → Gestures → <b>Quick Tap</b> → turn on → <b>Open app</b> → <b>Finora Quick</b>.')}
    ${fold('Quick settings tile', 'Swipe down twice, tap the pencil icon and drag <b>Quick add</b> into your tiles.')}
    ${fold('Press and hold the icon', 'Press and hold the Finora icon and choose <b>Quick add</b>.')}
    ${fold('Why not a double tap on the home screen itself?', 'Android only lets an app watch your taps outside itself if it has an accessibility service or can draw over other apps. Banking apps like YONO SBI warn about exactly those apps, so Finora does not use them. The options above work without them.')}
    <button class="btn ghost mt" onclick="closeSheet()">Close</button>`);
}
SWFN.nroast = on => localStorage.setItem('roast', on ? 'on' : 'off');
SWFN.nauto = on => FinoraApp.setAutoSave(on);
SWFN.nsecure = on => FinoraApp.setSecure(on);
SWFN.sendauto = on => { if (on) { if (FinoraApp.enableAutoSend() === 'asked') toast('Allow “Send SMS” in the Android popup'); } else FinoraApp.disableAutoSend(); };
const SAMPLE = { '{name}': 'Ramu', '{amount}': '1,500', '{date}': '15 Dec 2026', '{late}': '9' };
const fillSample = t => t.replace(/\{(name|amount|date|late)\}/g, m => SAMPLE[m]).replace(/\{sender\}/g, ME.name || 'you');
const msgPreview = () => { const p = $('#rm-prev'); if (!p) return; const k = segVal('rm-tone') || 'pro';
  p.innerHTML = k === 'custom' ? '<b>Preview</b><br>' + esc(fillSample($('#rm-t').value)) : `<b>On time</b><br>${esc(fillSample(ME.tones[k].soon))}<br><br><b>9 days late</b><br>${esc(fillSample(ME.tones[k].later))}`; };
const insertTag = tag => { const t = $('#rm-t'), a = t.selectionStart ?? t.value.length; t.value = t.value.slice(0, a) + tag + t.value.slice(t.selectionEnd ?? a); t.focus(); t.setSelectionRange(a + tag.length, a + tag.length); msgPreview(); };
const saveMsg = async () => { try { const k = segVal('rm-tone'), body = { remind_tone: k }; if (k === 'custom') body.remind_msg = $('#rm-t').value; ME = await api('/settings', { method: 'POST', body }); msgPreview(); toast('Saved'); } catch (e) { toast(e.message); } };
document.addEventListener('click', e => { if (e.target.closest('#rm-tone')) setTimeout(() => { const o = $('#rm-own'); if (o) o.style.display = segVal('rm-tone') === 'custom' ? 'block' : 'none'; msgPreview(); }, 0); });
/* Routine test: shows what Finora can see right now, so you know exactly which step is missing. */
function routineTest() {
  let r = {}; try { r = JSON.parse(FinoraApp.routineCheck()); } catch (e) { r = { error: 'Could not check' }; }
  const row = (ok, t, s) => `<div class="chk ${ok ? 'ok' : 'no'}"><i>${ok ? '✓' : '!'}</i><span><b>${t}</b><small>${s}</small></span></div>`;
  openSheet(`<h3>Routine check</h3><p class="mu" style="margin-bottom:6px">This is what a routine would see right now. Nothing is saved by this check.</p>
    ${row(r.allowed, 'Permission to read recent messages', r.allowed ? 'Allowed' : 'Not allowed yet. Switch on “Samsung Modes and Routines” above.')}
    ${r.allowed ? row(r.total > 0, 'Messages in the last hour', r.total > 0 ? r.total + ' found' : 'None. Send yourself a test bank-style message, or wait for a real one.') : ''}
    ${r.allowed ? row(r.bank > 0, 'Bank messages among them', r.bank > 0 ? r.bank + ' found, latest ' + (r.minutes < 1 ? 'just now' : r.minutes + ' min ago') : 'None. Bank messages must be normal SMS from a bank sender, not RCS chat.') : ''}
    ${r.error ? `<p class="err">${esc(r.error)}</p>` : ''}
    ${r.allowed ? `<button class="btn" onclick="closeSheet();FinoraApp.runRoutineTest()">Save the bank messages from the last hour</button>` : `<button class="btn" onclick="closeSheet();FinoraApp.enableReadSms()">Allow reading recent messages</button>`}
    <button class="btn ghost" onclick="closeSheet()">Close</button>`);
}
SWFN.npin = on => { if (on) FinoraApp.enablePin(); else FinoraApp.disablePin(); };
/* inside the Android app: capture bank SMS on the phone itself. No shortcut or routine is needed. */
function connectNative() {
  const fold = (t, b) => `<div class="fold"><button type="button" onclick="this.parentNode.classList.toggle('open')">${t}${ic('chev', 14)}</button><div class="b">${b}</div></div>`;
  openSheet(`<h3>Capture bank SMS automatically</h3><p class="mu">Finora reads bank messages on this phone and opens a small card to confirm. Nothing leaves your phone, and no shortcut or routine is needed.</p>
    <div class="swrow" style="border-top:1px solid var(--line);margin-top:12px"><span><b>Automatic capture</b><p>Only messages from banks and apps are used. Never a friend’s chat, an OTP or a code.</p></span>${sw('nsms', FinoraApp.smsEnabled())}</div>
    <div class="step-n"><b class="n">1</b><div>Turn the switch on and tap <b>Allow</b> when Android asks about SMS.</div></div>
    <div class="step-n"><b class="n">2</b><div>If Android blocks it, open <b>App info</b>, tap <b>⋮</b> (top right), choose <b>Allow restricted settings</b>, then <b>Permissions → SMS → Allow</b>. Android does this for apps installed outside the Play Store.<button type="button" class="btn ghost small g" style="margin-top:8px" onclick="FinoraApp.openAppSettings()">Open app settings</button></div></div>
    <div class="step-n"><b class="n">3</b><div>Press <b>Send a test</b>. A notification appears. Tap it to see the small card, then choose <b>Not a payment, discard</b>.<button type="button" class="btn lime small g" style="margin-top:8px" onclick="FinoraApp.testSms()">Send a test</button></div></div>
    ${fold('Open the quick card any time (manual entry)', 'Double-tap an empty spot on Home. Or swipe down twice, tap the pencil icon and drag the <b>Quick add</b> tile into your quick settings. Or press and hold the Finora icon and choose <b>Quick add</b>. Or turn on the always-visible notification below.')}
    <div class="swrow"><span><b>Quick add notification</b><p>A quiet notification you can tap to add a payment from anywhere.</p></span>${sw('npin', FinoraApp.pinEnabled())}</div>
    ${fold('If it does not work', 'Allow notifications for Finora. Set battery for Finora to <b>Unrestricted</b> (Settings → Apps → Finora → Battery). Bank messages must arrive as normal SMS, not RCS chat. Finora ignores messages from phone numbers and anything that looks like a code. On Samsung you can also use <b>Modes and Routines</b> to open <b>Finora Quick</b> from any trigger you like.')}
    ${fold('Banking apps like YONO SBI', 'Some banking apps warn about apps that can watch the screen or draw over it. Finora uses neither: no accessibility service, no “display over other apps”, no screen capture and no internet. It only sees new messages as they arrive (and, if you use Modes and Routines, the last few minutes of messages when the routine runs). You can also switch on <b>Privacy screen</b> in Settings.')}
    ${fold('Where your data is', 'Your payments are saved in a private database inside this app on your phone. There is no account and no server. If you uninstall the app or clear its data, the data is gone, so save a backup file from Settings first.')}`);
}
function eraseSheet() {
  openSheet(`<h3>Erase all my entries</h3><p class="mu">This deletes every payment, card, person, loan, investment, reminder and limit. Your account stays, so you can start fresh. It cannot be undone.</p>
    <label>Type ERASE to confirm</label><input id="er-t" autocomplete="off" autocapitalize="characters" placeholder="ERASE"><button class="btn danger" id="er-ok" data-ok>Erase everything</button><button class="btn ghost" onclick="closeSheet()">Cancel</button>`);
  $('#er-ok').onclick = async () => { try { const r = await api('/data/clear', { method: 'POST', body: { confirm: $('#er-t').value } }); cards = []; PPL = []; closeSheet(); toast('Erased ' + r.erased + ' entries'); ME = await api('/me'); go('home'); } catch (e) { toast(e.message); } };
}
async function settingsView() {
  const [u, rec] = await Promise.all([api('/me'), api('/recurring')]); ME = u;
  const mode = localStorage.getItem('mode') || 'system', pro = u.plan === 'pro', nOk = 'Notification' in window && Notification.permission === 'granted' && !localStorage.getItem('notif_off'), locked = !!localStorage.getItem('lock');
  return `<header class="top l"><div style="display:flex;gap:10px;align-items:center"><button class="ib" onclick="go('home')" aria-label="Back"><span class="flip">${ic('chev', 18)}</span></button><h2>Settings</h2></div></header>
  <section class="card"><button class="row" style="width:100%" onclick="editName()"><span style="display:flex;gap:12px;align-items:center;text-align:left"><span class="av">${esc((u.name || 'F').slice(0, 2).toUpperCase())}</span><span><b>${esc(u.name)}</b><p class="mu sm">Saved on this phone only</p></span></span><span class="plan">EDIT</span></button></section>
  <section class="card"><h3>Appearance</h3><div class="modes">${MODES.map(k => `<button data-m="${k}" class="${mode === k ? 'on' : ''}" onclick="setMode('${k}')"><span class="mp ${k}"><i></i><i></i></span>${k[0].toUpperCase() + k.slice(1)}</button>`).join('')}</div></section>
  <section class="card"><h3>Reminders</h3><label style="margin-top:0">Warn me before a due date</label>${seg('rd', [[1, '1 day'], [3, '3 days'], [5, '5 days'], [7, '7 days']], u.remind_days)}
</section>
  <section class="card"><h3>Automation</h3><p class="mu">Two ways to add bank payments by themselves. Use either, or both: the same payment is never saved twice.</p>
    <button class="kv" onclick="connectNative()"><span><b>Automatic capture</b><br><span class="mu sm">Finora reads each new bank message itself</span></span><span>${ic('chev', 14)}</span></button>
    <div class="swrow" style="border-top:1px solid var(--line);margin-top:10px"><span><b>Samsung Modes and Routines</b><p>A routine opens Finora when a bank message arrives. Finora then reads the last few minutes of messages and keeps only bank alerts.</p></span>${sw('nread', FinoraApp.readSmsEnabled())}</div>
    <div class="acts" style="margin-top:6px"><button type="button" class="btn lime small g" onclick="routineGuide()">Set up the routine</button><button type="button" class="btn ghost small g" onclick="routineTest()">Test the routine</button></div>
    <button class="kv" onclick="widgetSheet()" style="margin-top:12px"><span><b>Quick add on your home screen</b><br><span class="mu sm">Widget, side key double press, quick tile</span></span><span>${ic('chev', 14)}</span></button></section>
  <section class="card"><h3>Your Wrap</h3><p class="mu">A story of your week or month: totals, top category, danger day, and a verdict. Saved as a picture if you want to share it.</p>
    <div class="acts"><button type="button" class="btn lime small g" onclick="openWrap('week')">Open this week</button><button type="button" class="btn ghost small g" onclick="openWrap('month')">Open this month</button></div>
    <div class="swrow"><span><b>Roast lines</b><p>Off shows only plain facts.</p></span>${sw('nroast', roastOn())}</div></section>
  <section class="card"><h3>Smart alerts</h3>
    <div class="swrow"><span><b>Budget alerts</b><p>A heads-up when a category reaches 80% and when it goes over.</p></span>${sw('nbudget', FinoraApp.smartBudget())}</div>
    <div class="swrow"><span><b>Weekly summary</b><p>Every Sunday: what you spent, and where most of it went.</p></span>${sw('nweekly', FinoraApp.smartWeekly())}</div></section>
  <section class="card"><h3>Reminders to people</h3><p class="mu">Finora can text people who owe you money, so you never type the message yourself. Switch it on for each person in their profile.</p>
    <div class="swrow"><span><b>Allow Finora to send these texts</b><p>Sent from your SIM. Your carrier’s normal SMS charges apply.</p></span>${sw('sendauto', FinoraApp.autoSendEnabled())}</div>
    <label>Tone for new people</label>${seg('rm-tone', [['friend', 'Friend'], ['pro', 'Professional'], ['firm', 'Strict'], ['auto', 'Smart'], ['custom', 'Mine']], u.remind_tone)}
    <p class="hint">The wording gets firmer by itself the later someone is. You can change the tone for each person.</p>
    <div id="rm-own" style="display:${u.remind_tone === 'custom' ? 'block' : 'none'}"><label>Your own message</label><textarea id="rm-t" rows="5" maxlength="320" oninput="msgPreview()">${esc(u.remind_msg)}</textarea>
      <div class="chips" style="margin-top:8px">${['{name}', '{amount}', '{date}', '{sender}', '{late}'].map(t => `<button type="button" onclick="insertTag('${t}')">${t}</button>`).join('')}</div></div>
    <div id="rm-prev" class="prev"></div>
    <div class="acts"><button type="button" class="btn lime small g" onclick="saveMsg()">Save</button></div></section>
  <section class="card"><h3>This phone</h3><div class="swrow" style="border-top:0;padding-top:0"><span><b>Capture bank SMS automatically</b><p>A small card opens after each bank message.</p><button type="button" class="lnk" onclick="connectSheet()">Set up and test</button></span>${sw('nsms', FinoraApp.smsEnabled())}</div>
    <div class="swrow"><span><b>Save payments automatically</b><p>Bank messages become entries on their own. A notification lets you Edit or Undo.</p></span>${sw('nauto', FinoraApp.autoSave())}</div>
    <div class="swrow"><span><b>Reminders when the app is closed</b><p>A check around 9 am for bills and money owed to you.</p><button type="button" class="lnk" onclick="testAlert()">Send a test alert</button></span>${sw('nalerts', FinoraApp.alertsEnabled())}</div>
    <button class="kv" onclick="FinoraApp.openQuick()"><span>Open the quick add card</span><span>${ic('chev', 14)}</span></button>
    <p class="hint mt">Tip: double-tap an empty spot on Home to open it. You can also add the <b>Finora Quick add</b> tile to your quick settings panel (swipe down, pencil icon), or press and hold the Finora icon.</p></section>
  <section class="card"><h3>Security</h3><div class="swrow" style="border-top:0;padding-top:0"><span><b>App lock</b><p>A 4-digit PIN on this phone.</p></span>${sw('lock', locked)}</div>
    <div class="swrow"><span><b>Privacy screen</b><p>Hides Finora in recent apps and blocks screenshots and screen recording.</p></span>${sw('nsecure', FinoraApp.secureEnabled())}</div>
    </section>
  <section class="card"><h3>Monthly PDF report</h3><p class="mu" style="margin-bottom:10px">Charts, payees, seal and all. Opens with your password if you set one.</p>
    <button type="button" class="pick" onclick="pickMonth(RM,m=>{RM=m;render()})">${ic('cal', 18)}<span>${monthName(RM)}</span></button><button type="button" class="btn g" onclick="getFile('/api/report?month=${RM}')">${ic('dl', 18)} Save PDF</button>
    <button class="kv" style="margin-top:12px" onclick="editPdfPw()"><span>PDF password</span><span class="mu">${u.has_pdf_pw ? 'Change' : 'Set'}</span></button></section>
  <section class="card"><div class="row"><h3>Recurring & EMI</h3><button class="chip" onclick="addRec()">${ic('plus', 14)} Add</button></div>
    ${rec.map(r => `<div class="tx first" style="border-top:1px solid var(--line)"><div style="flex:1"><p>${esc(r.name)}</p><p class="mu sm">Every month on the ${r.day_of_month}${['th', 'st', 'nd', 'rd'][(r.day_of_month % 100 > 10 && r.day_of_month % 100 < 14) || r.day_of_month % 10 > 3 ? 0 : r.day_of_month % 10]} · ${MNAME[r.method]}</p></div><b>${inr(r.amount)}</b><button class="ib" onclick="delRec(${r.id})" aria-label="Stop">${ic('x', 16)}</button></div>`).join('') || '<p class="empty">Add a subscription, rent or an EMI once. Finora posts it every month.</p>'}</section>
  <section class="card"><h3>Your data</h3><p class="mu" style="margin-bottom:6px">Everything stays on this phone. Finora keeps your last <b>3 months</b> of payments and removes older ones automatically. People, loans and reminders are kept. Save a backup or a PDF before a month drops off.</p>
    <button class="kv" onclick="getFile('/api/export')"><span>Save a backup file</span><span>${ic('dl', 16)}</span></button>
    <button class="kv" onclick="getFile('/api/export/csv')"><span>Save a spreadsheet (CSV) for Excel</span><span>${ic('dl', 16)}</span></button>
    <button class="kv" onclick="eraseSheet()"><span class="danger-t">Erase all my entries</span><span>${ic('chev', 14)}</span></button></section>
  <section class="card"><h3>About</h3><button class="kv" onclick="finOpen()"><span>Ask Fin (help)</span><span>${ic('chev', 14)}</span></button><button class="kv" onclick="legalSheet('terms')"><span>Terms</span><span>${ic('chev', 14)}</span></button>
    <button class="kv" onclick="legalSheet('privacy')"><span>Privacy</span><span>${ic('chev', 14)}</span></button><button class="kv" onclick="contactSheet()"><span>Contact us</span><span>${ic('chev', 14)}</span></button>
    <div class="c mt">${logo(40)}<p class="mu sm mt">Version ${APP.version} · money moves in cycles</p></div></section>`;
}
document.addEventListener('change', e => { if (e.target.id === 'rd') setRemind(+segVal('rd')); });

/* ----- navigation: built once, the pill slides ----- */
const views = { home, analytics, cards: cardsView, people: peopleView, invest: investView, budgets: budgetsView, settings: settingsView };
const NAV = [['home', 'home', 'Home'], ['analytics', 'chart', 'Stats'], ['cards', 'card', 'Cards'], ['people', 'users', 'People'], ['invest', 'trend', 'Invest']];
const order = t => { const i = NAV.findIndex(n => n[0] === t); return i < 0 ? 9 : i; };
let prevTab = null;
const buildNav = () => { $('#nav').innerHTML = '<i class="pill"></i>' + NAV.map(([k, i, l]) => `<button data-t="${k}" onclick="go('${k}')" aria-label="${l}">${ic(i, 22)}<span>${l}</span></button>`).join(''); };
function syncNav() { const idx = NAV.findIndex(n => n[0] === tab), p = $('#nav .pill'); document.querySelectorAll('#nav button').forEach(x => x.classList.toggle('on', x.dataset.t === tab)); p.style.opacity = idx < 0 ? 0 : 1; if (idx >= 0) p.style.transform = `translateX(${idx * 100}%)`; }
function countUps() { if (matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  document.querySelectorAll('#view [data-n]').forEach(el => { const to = +el.dataset.n || 0; if (!to) return; const t0 = performance.now(), D = 900; const f = t => { const k = Math.min((t - t0) / D, 1), e = 1 - Math.pow(1 - k, 4); el.textContent = inr(to * e); if (k < 1) requestAnimationFrame(f); else el.textContent = inr(to); }; requestAnimationFrame(f); }); }
async function render() {
  document.body.dataset.tab = tab; if (!$('#nav .pill')) buildNav(); syncNav(); $('#fab').innerHTML = ic('plus', 26); $('#finb').firstElementChild || ($('#finb').innerHTML = finFace(34));
  const v = $('#view'), t = tab; let html;
  try { html = await views[t](); } catch (e) { if (e.message === 'locked' || e.message === 'locked_history') { if (e.message === 'locked_history') { month = today().slice(0, 7); } return; } html = `<div class="empty">${logo(40, false)}<p style="margin-top:8px">${esc(e.message)}</p><button class="btn small" onclick="render()">Try again</button></div>`; }
  if (t !== tab) return; v.innerHTML = html;
  if (prevTab !== t) { const dir = prevTab === null ? '' : order(t) > order(prevTab) ? 'r' : 'l'; v.className = ''; void v.offsetWidth; v.className = 'enter ' + dir; countUps(); }
  prevTab = t; if (typeof msgPreview === 'function') msgPreview();
}
