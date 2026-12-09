"""Runs the real screens in Chromium with a fake phone bridge wired to the real Python:  python tests/ui_harness.py
It checks first-run, adding a payment, every tab, settings, the quick card and the legal pages, and fails on any JS error."""
import http.server, json, os, sys, tempfile, threading, urllib.parse
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "android", "app", "src", "main")
sys.path.insert(0, os.path.join(ROOT, "python"))
import local_api as L
L.init(tempfile.mkdtemp(), os.path.join(ROOT, "assets", "fonts"))
ASSETS = os.path.join(ROOT, "assets")

class H(http.server.SimpleHTTPRequestHandler):
    def __init__(s, *a, **k): super().__init__(*a, directory=ASSETS, **k)
    def log_message(s, *a): pass
    def do_POST(s):
        n = int(s.headers.get("content-length", 0)); d = json.loads(s.rfile.read(n))
        out = L.handle(d["m"], d["u"], d["b"]).encode()
        s.send_response(200); s.send_header("content-type", "application/json"); s.end_headers(); s.wfile.write(out)
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H); port = srv.server_address[1]
threading.Thread(target=srv.serve_forever, daemon=True).start()

BRIDGE = """
window.__calls = []; window.__native = [];
window.FinoraApp = {
  isApp: () => true,
  call: (id, m, u, b) => { const x = new XMLHttpRequest(); x.open('POST', '/__call', false); x.send(JSON.stringify({m, u, b})); setTimeout(() => window.__finReply(id, x.responseText), 5); },
  saveFile: (n, t, b) => window.__native.push(['saveFile', n, t, b.length]), openUrl: u => window.__native.push(['openUrl', u]),
  openQuick: () => window.__native.push(['openQuick']), saveSession() {}, clearSession() {}, setTheme() {}, notify() {}, testSms() {}, openAppSettings() {},
  smsEnabled: () => false, enableSms: () => 'asked', disableSms() {}, alertsEnabled: () => false, enableAlerts: () => 'granted', disableAlerts() {},
  pinEnabled: () => false, enablePin: () => 'granted', disablePin() {}, autoSave: () => true, setAutoSave() {}, autoSendEnabled: () => false,
  routineCheck: () => JSON.stringify({allowed: true, total: 2, bank: 1, minutes: 3}), enableReadSms: () => 'granted', enableAutoSend: () => 'granted', disableAutoSend() {}, sendSms: (p, t) => { window.__native.push(['sendSms', p, t]); return 'sent'; }, secureEnabled: () => false, setSecure() {}, openMain() {}, contactsEnabled: () => true, enableContacts: () => 'granted', pickContact() { window.__native.push(['pickContact']); },
  searchContacts: q => JSON.stringify([{name: 'Ramu Sharma', phone: '+919876543210'}, {name: 'Ramesh K', phone: '+919811111111'}].filter(c => c.name.toLowerCase().includes(q.toLowerCase()))), readSmsEnabled: () => false, enableReadSms: () => 'granted',
  runRoutineTest() { window.__native.push(['routineTest']); }, pinWidget: () => 'asked', smartBudget: () => true, setSmartBudget() {}, smartWeekly: () => true, setSmartWeekly() {}
};"""
from playwright.sync_api import sync_playwright
errs = []; ok = lambda c, m: print(("OK   " if c else "FAIL ") + m) or (c or (errs.append(m)))
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(viewport={"width": 390, "height": 800}, has_touch=True)
    ctx.add_init_script(BRIDGE)
    ctx.route("**/__call", lambda r: r.fulfill(status=200, body=L.handle(*(lambda d: (d["m"], d["u"], d["b"]))(json.loads(r.request.post_data))), content_type="application/json"))
    pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append("JS error: " + str(e) + " @ " + str(getattr(e, "stack", ""))[:300])); pg.on("console", lambda m: m.type == "error" and errs.append("console: " + m.text))
    pg.goto(f"http://127.0.0.1:{port}/index.html"); pg.wait_for_selector("#a-name", timeout=8000)
    ok(pg.is_visible("#a-name") and "Get started" in pg.inner_text("#a-ok"), "first run asks only for a name (no email, no password)")
    pg.fill("#a-name", "Harshit"); pg.click("#a-ok"); pg.wait_for_selector("#w-ok", timeout=5000)
    ok("Welcome, Harshit" in pg.inner_text("#gate"), "name saved, goal step shown"); pg.click("text=Skip for now"); pg.wait_for_selector("#view .card, #view h1, #view section", timeout=5000)
    pg.wait_for_timeout(600); ok(pg.is_visible("#fab"), "Home shows")
    pg.click("#fab"); pg.wait_for_selector("#sheet", state="visible"); pg.wait_for_timeout(400)
    inp = pg.locator("#sheet input").first; txt = pg.inner_text("#sheet"); ok("Spent" in txt or "Amount" in txt, "add-payment sheet opens")
    for tab in ("analytics", "cards", "people", "invest"):
        pg.evaluate(f"go('{tab}')"); pg.wait_for_timeout(500); ok(len(pg.inner_text("#view")) > 20, f"{tab} screen renders")
    pg.evaluate("go('settings')"); pg.wait_for_timeout(600); st = pg.inner_text("#view")
    ok("Saved on this phone only" in st and "Upgrade" not in st and "Log out" not in st and "Install" not in st, "settings: no account, no upgrade, no log out, no install")
    ok("3 months" in st and "backup" in st.lower(), "settings explains the 3-month rule and backups")
    pg.click("text=Save a backup file"); pg.wait_for_timeout(500); ok(any(n[0] == "saveFile" and n[1].endswith(".json") for n in pg.evaluate("window.__native")), "backup button hands a file to the phone")
    pg.click("text=Save PDF"); pg.wait_for_timeout(2500); ok(any(n[0] == "saveFile" and n[1].endswith(".pdf") and n[3] > 10000 for n in pg.evaluate("window.__native")), "PDF button hands a real PDF to the phone")
    ok("Reminders to people" in st and "Save payments automatically" in st and "Privacy screen" in st, "settings has: reminders to people, auto-save, privacy screen")
    pg.click("#rm-tone [data-v=friend]"); pg.wait_for_timeout(100); ok("Hey Ramu" in pg.inner_text("#rm-prev") and "9 days late" in pg.inner_text("#rm-prev"), "tone preview shows on-time and late wording")
    pg.click("#rm-tone [data-v=custom]"); pg.wait_for_timeout(100)
    pg.fill("#rm-t", "Hi {name}, {sender} here: Rs {amount} due {date}. Thanks"); pg.wait_for_timeout(100); ok("Hi Ramu, Harshit here: Rs 1,500 due 15 Dec 2026" in pg.inner_text("#rm-prev"), "message preview fills name, amount, date and sender")
    pg.click("#rm-own ~ .acts >> text=Save"); pg.wait_for_timeout(500); import core as C; ok(C.me(1)["remind_msg"].startswith("Hi {name}"), "edited reminder message is saved")
    pg.click("#rm-tone [data-v=pro]"); pg.click("#rm-own ~ .acts >> text=Save"); pg.wait_for_timeout(500); ok(C.me(1)["remind_tone"] == "pro", "switching back to Professional restores the formal message")
    # a person who owes money: open message sheet, set phone, send, auto
    import datetime as dt
    L.handle("POST", "/api/ledger", json.dumps({"person": "Ramu", "kind": "lent", "amount": 1500, "date": dt.date.today().isoformat(), "due": (dt.date.today() + dt.timedelta(days=2)).isoformat()}))
    pg.evaluate("lendSheet()"); pg.wait_for_selector("#l-name"); pg.type("#l-name", "ram", delay=40); pg.wait_for_selector(".sugg button"); sug = pg.inner_text(".sugg")
    ok("Ramu Sharma" in sug and "+919876543210" in sug and "Ramesh" in sug, "typing 'ram' shows matching contacts with their numbers")
    pg.click(".sugg button >> nth=0"); ok(pg.input_value("#l-name") == "Ramu Sharma" and pg.get_attribute("#l-name", "data-phone") == "+919876543210", "choosing a contact fills the name and keeps the number")
    pg.click("text=Pick from contacts"); pg.wait_for_timeout(200); ok(any(n[0] == "pickContact" for n in pg.evaluate("window.__native")), "Pick from contacts opens the phone's contact list")
    pg.evaluate("window.onContactPicked('Sita Devi', '+919000000001')"); ok(pg.input_value("#l-name") == "Sita Devi", "a contact chosen in the phone's list fills the name")
    pg.evaluate("closeSheet()"); pg.wait_for_timeout(300)
    pg.evaluate("go('people')"); pg.wait_for_timeout(500); pg.click("text=Ramu"); pg.wait_for_selector("text=Message Ramu"); pg.click("text=Message Ramu"); pg.wait_for_selector("#rp-msg")
    ok("Hello Ramu" in pg.input_value("#rp-msg") and "Harshit" in pg.input_value("#rp-msg"), "person message is ready-made and formal")
    pg.fill("#rp-ph", "9876543210"); pg.click("[data-sw=rpauto]"); pg.wait_for_timeout(500)
    pg.fill("#rp-rate", "9"); pg.click("#rp-int"); pg.wait_for_timeout(600)
    ok("9% per year" in pg.inner_text("#rp-owe"), "interest button sets 9% a year and the owe box shows it")
    ok("interest up to today" in pg.input_value("#rp-msg") or "{interest}" not in pg.input_value("#rp-msg"), "message is refreshed after the interest changes")
    pg.click("#rp-every >> text=Weekly"); pg.wait_for_timeout(600); ok(C.q("SELECT remind_every e FROM people WHERE name='Ramu'", (), True)["e"] == 7, "how-often choice (weekly) is saved for that person")
    pg.click("#rp-every >> text=3 hr"); pg.wait_for_timeout(600); ok(C.q("SELECT remind_hours h, remind_every e FROM people WHERE name='Ramu'", (), True) == {"h": 3, "e": 0}, "3-hourly interval is saved and clears the day interval")
    pg.click("#rp-tone >> text=Smart"); pg.wait_for_timeout(700); ok(C.q("SELECT remind_tone t FROM people WHERE name='Ramu'", (), True)["t"] == "auto", "Smart tone is saved for that person")
    pg.click("#rp-tone >> text=Friend"); pg.wait_for_timeout(700); ok("Hey Ramu" in pg.input_value("#rp-msg"), "Friend tone writes a casual message")
    pg.click("#rp-tone >> text=Professional"); pg.click("#rp-every >> text=Weekly"); pg.wait_for_timeout(600)
    ok(C.q("SELECT auto_remind FROM people WHERE name='Ramu'", (), True)["auto_remind"] == 1, "auto-remind switch saves for that person")
    pg.click("#rp-send"); pg.wait_for_timeout(600); ok(any(n[0] == "sendSms" and n[1] == "+919876543210" and "Hello Ramu" in n[2] for n in pg.evaluate("window.__native")), "Send now hands the text to the phone")
    pg.evaluate("closeSheet()"); pg.wait_for_timeout(300); pg.evaluate("go('settings')"); pg.wait_for_timeout(500)
    ok("Automation" in st and "Smart alerts" in st and "spreadsheet" in st.lower(), "settings has Automation, Smart alerts and CSV export")
    pg.click("text=Test the routine"); pg.wait_for_selector("#sheet .chk"); ok("Bank messages among them" in pg.inner_text("#sheet") and "1 found" in pg.inner_text("#sheet"), "Test the routine shows a clear check list"); pg.click("text=Save the bank messages from the last hour"); pg.wait_for_timeout(300); ok(any(n[0] == "routineTest" for n in pg.evaluate("window.__native")), "the test button then runs the routine action")
    pg.click("text=Set up the routine"); pg.wait_for_selector("#sheet", state="visible"); pg.wait_for_timeout(300); rg = pg.inner_text("#sheet")
    ok("Open app or do app action" in rg and "Auto-add the latest bank message" in rg, "routine guide names the exact actions"); pg.evaluate("closeSheet()"); pg.wait_for_timeout(300)
    pg.click("text=Quick add on your home screen"); pg.wait_for_selector("#sheet", state="visible"); pg.wait_for_timeout(300); ws = pg.evaluate("document.querySelector('#sheet').textContent")
    ok("Side button" in ws and "Quick Tap" in ws and "accessibility" in ws, "home-screen sheet explains widget, side key, Quick Tap and why no home-screen double tap"); pg.evaluate("closeSheet()"); pg.wait_for_timeout(300)
    pg.click("text=Save a spreadsheet (CSV) for Excel"); pg.wait_for_timeout(600); ok(any(n[0] == "saveFile" and n[1].endswith(".csv") for n in pg.evaluate("window.__native")), "CSV export hands a spreadsheet to the phone")
    pg.evaluate("legalSheet('privacy')"); pg.wait_for_timeout(400); pt = pg.inner_text("#sheet"); ok("no internet permission" in pt and "Sending texts" in pt and "Modes and Routines" in pt, "privacy text covers: no internet, sending texts, routine scan"); pg.evaluate("closeSheet()")
    pg.evaluate("contactSheet()"); pg.wait_for_timeout(400); pg.fill("#ct-msg", "hello there"); pg.click("#ct-ok"); pg.wait_for_timeout(200)
    ok(any(n[0] == "openUrl" and n[1].startswith("mailto:notes.piles@gmail.com") for n in pg.evaluate("window.__native")), "Write an email opens the mail app")
    pg.evaluate("closeSheet()")
    # Weekly Wrap story (with some payments to talk about; removed again afterwards)
    import core as C3, db as D3, datetime as dt3
    nowd = dt3.datetime.now()
    for amt, mer, cat, back, hour in ((420, "Swiggy", "Food & Dining", 0, 23), (310, "Swiggy", "Food & Dining", 1, 13), (260, "Swiggy", "Food & Dining", 2, 21), (5200, "Amazon", "Shopping", 3, 15), (180, "Ola", "Travel", 1, 9), (90, "Chai Point", "Food & Dining", 4, 8)):
        D3.ins("INSERT INTO transactions(user_id,amount,type,merchant,category,method,txn_date,source,status) VALUES(1,?,'debit',?,?,'upi',?,'seed','confirmed')",
               (amt, mer, cat, (nowd - dt3.timedelta(days=back)).replace(hour=hour, minute=30).isoformat(timespec="minutes")))
    pg.evaluate("go('home')"); pg.wait_for_timeout(500); ok("Your week, wrapped" in pg.inner_text("#view"), "Home has a Wrap card")
    pg.click("text=Your week, wrapped"); pg.wait_for_selector("#wrap .ws.on", timeout=5000); pg.wait_for_timeout(900)
    nslides = pg.evaluate("document.querySelectorAll('#wrap .ws').length"); ok(nslides >= 8, f"wrap has {nslides} slides")
    seen = []
    for i in range(nslides - 1):
        seen.append(pg.inner_text("#wrap .ws.on").replace("\n", " ")[:70]); pg.wait_for_timeout(1700 if i in (1, 2) else 400)
        pg.mouse.click(300, 400)
    pg.wait_for_timeout(900); last = pg.inner_text("#wrap .ws.on"); ok("The " in last and "Save as image" in last, "last slide is the verdict with the Save button: " + last.split("\n")[1][:30])
    typed = pg.evaluate("[...document.querySelectorAll('#wrap [data-type]')].map(p => p.textContent.length > 10).filter(Boolean).length"); ok(typed >= 1, "roast lines type themselves out")
    pg.click("text=Save as image"); pg.wait_for_timeout(700); ok(any(n[0] == "saveFile" and n[1].endswith(".png") and n[3] > 20000 for n in pg.evaluate("window.__native")), "Save as image hands a real PNG to the phone")
    pg.evaluate("localStorage.setItem('roast','off')"); pg.evaluate("closeWrap()"); pg.evaluate("openWrap('week')"); pg.wait_for_selector("#wrap .ws.on"); pg.wait_for_timeout(300); pg.mouse.click(300, 400); pg.wait_for_timeout(2400)
    ok("THE FACT" in pg.inner_text("#wrap"), "roasts can be switched off: plain facts instead"); pg.evaluate("localStorage.setItem('roast','on')")
    pg.evaluate("closeWrap()"); pg.evaluate("openWrap('month')"); pg.wait_for_selector("#wrap .ws.on"); ok("MONTH" in pg.inner_text("#wrap").upper(), "month wrap opens")
    ok(pg.evaluate("window.finoraBack()") is True and pg.query_selector("#wrap") is None, "Android back closes the Wrap")
    D3.run("DELETE FROM transactions WHERE source='seed'")
    # double tap on an empty spot
    pg.evaluate("go('home')"); pg.wait_for_timeout(500)
    pg.evaluate("""() => { const t = (x, y) => { const e = new Event('touchend', { bubbles: true }); e.changedTouches = [{ clientX: x, clientY: y }]; document.querySelector('#view').dispatchEvent(e); }; t(200, 700); setTimeout(() => t(202, 701), 120); }""")
    pg.wait_for_timeout(500); ok(any(n[0] == "openQuick" for n in pg.evaluate("window.__native")), "double-tap on empty Home opens the quick card")
    # quick card page
    q = ctx.new_page(); q.on("pageerror", lambda e: errs.append("quick JS error: " + str(e))); q.goto(f"http://127.0.0.1:{port}/q.html"); q.wait_for_selector("#q-amt", timeout=6000)
    q.fill("#q-amt", "150"); q.fill("#q-mer", "ola"); q.wait_for_timeout(900); ok("Travel" in q.inner_text("#qc"), "quick card: typing 'ola' suggests Travel")
    ok(q.evaluate("(() => { const b = document.querySelector('#q-ok').getBoundingClientRect(); return b.bottom <= innerHeight + 1 && b.top >= 0; })()"), "quick card: Save button is on screen")
    ok("Save payment" in q.inner_text("#q-ok"), "quick card: Save button is labelled")
    q.click("#q-ok"); q.wait_for_timeout(900)
    import core; ok(core.summary(1, None)["total"] == 150, "quick card saved the payment into the database")
    e = ctx.new_page(); e.on("pageerror", lambda x: errs.append("edit JS error: " + str(x))); import core as C2
    tid = C2.q("SELECT id FROM transactions ORDER BY id DESC LIMIT 1", (), True)["id"]
    e.goto(f"http://127.0.0.1:{port}/q.html?edit={tid}"); e.wait_for_selector("#q-amt", timeout=6000)
    ok("Edit payment" in e.inner_text("#qb") and e.input_value("#q-amt") == "150", "edit mode loads the saved payment")
    e.fill("#q-amt", "175"); e.click("#q-ok"); e.wait_for_timeout(900)
    ok(C2.summary(1, None)["total"] == 175, "editing replaces the old entry (no duplicate)")
    sp = ctx.new_page(); sp.on("pageerror", lambda x: errs.append("splash JS error: " + str(x))); sp.goto(f"http://127.0.0.1:{port}/index.html"); sp.wait_for_timeout(900)
    ok(sp.is_visible("#splash") and sp.evaluate("getComputedStyle(document.querySelector('.fs-line')).strokeDashoffset") != "100px", "start-up animation plays (logo draws itself)")
    sp.wait_for_timeout(3000); ok(sp.query_selector("#splash") is None, "start-up animation finishes and gets out of the way")
    b.close()
print("\nALL GOOD" if not errs else "\nPROBLEMS:\n" + "\n".join(errs)); sys.exit(1 if errs else 0)
