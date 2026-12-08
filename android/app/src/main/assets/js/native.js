/* Finora on the phone. The screens were written for a website, so this small file connects them to the app:
   - every request to /api/... is answered by the Python database inside the app (no server, no internet)
   - saving PDFs and backups, opening links in other apps, and the double-tap shortcut */
(function () {
  const A = window.FinoraApp;
  if (!A || !A.call) return;
  if (!localStorage.getItem('tk')) localStorage.setItem('tk', 'local');          // one person per phone, so nothing to sign in to
  const waiting = {}; let n = 0;
  window.__finReply = (id, text) => { const w = waiting[id]; if (w) { delete waiting[id]; w(text); } };
  const raw = (method, url, body) => new Promise(res => { const id = ++n; waiting[id] = res; A.call(id, method, url, body || ''); });
  const realFetch = window.fetch ? window.fetch.bind(window) : null;
  window.fetch = async (input, init) => {
    const url = typeof input === 'string' ? input : input.url;
    if (!/^\/api\//.test(url)) return realFetch(input, init);
    const m = ((init && init.method) || 'GET').toUpperCase();
    let out; try { out = JSON.parse(await raw(m, url, (init && init.body) || '')); } catch (e) { out = { status: 500, detail: 'Something went wrong. Please try again.' }; }
    return { ok: out.status < 400, status: out.status, json: async () => (out.status < 400 ? out.data : { detail: out.detail }) };
  };
  /* PDFs and backups: the phone saves them in Downloads and opens them */
  window.getFile = async url => {
    try { const out = JSON.parse(await raw('GET', url, '')); if (out.status >= 400) return toast(out.detail || 'Could not create the file');
      A.saveFile(out.data.name, out.data.mime, out.data.b64); } catch (e) { toast('Could not create the file'); } };
  window.open = u => { try { A.openUrl(String(u)); } catch (e) {} return null; };         // mail, WhatsApp, links: use the phone's own apps
  /* double-tap an empty spot on Home to open the quick add card */
  let last = 0, lx = 0, ly = 0;
  document.addEventListener('touchend', e => {
    const t = e.changedTouches && e.changedTouches[0]; if (!t) return;
    const now = Date.now();
    if (now - last < 320 && Math.hypot(t.clientX - lx, t.clientY - ly) < 36) {
      last = 0; const el = e.target;
      if (document.body.classList.contains('gated') || !el.closest || !el.closest('#view')) return;
      if (el.closest('input,textarea,select,button,a,label,[onclick],.card,.tx,.seg,.chips')) return;
      try { A.openQuick(); } catch (x) {}
    } else { last = now; lx = t.clientX; ly = t.clientY; }
  }, { passive: true });
})();
