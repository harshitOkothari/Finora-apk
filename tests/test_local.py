"""The on-phone API end to end (what the app really runs):  python tests/test_local.py"""
import base64
import datetime as dt
import json
import os
import re
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
PYDIR = os.path.join(HERE, "..", "android", "app", "src", "main", "python")
sys.path.insert(0, PYDIR)
import core, db, local_api as L  # noqa: E402

ok = lambda c, m: print(("OK   " if c else "FAIL ") + m) or (c or sys.exit(1))
call = lambda m, u, b=None: json.loads(L.handle(m, u, json.dumps(b) if b is not None else ""))
T = dt.date.today()

home = tempfile.mkdtemp()
L.init(home, os.path.join(HERE, "..", "android", "app", "src", "main", "assets", "fonts"))
ok(os.path.exists(os.path.join(home, "finora.db")), "database file is created inside the app folder")
ok(call("GET", "/api/config")["data"]["local"] is True, "config says local mode")
me = call("GET", "/api/me")["data"]
ok(me["plan"] == "pro" and me["name"] == "" and me["oldest"] == "0000-00", "one local account exists, no plan lock")
ok(call("POST", "/api/setup", {"name": " "})["status"] == 422, "name is required on first run")
ok(call("POST", "/api/setup", {"name": "Harshit"})["data"]["user"]["name"] == "Harshit", "first-run name is saved")
L.init(home)                                           # app restarted: same account, not a second one
ok(db.q("SELECT COUNT(*) n FROM users", (), True)["n"] == 1, "restarting the app keeps one account")

# adding, listing, summary
r = call("POST", "/api/transactions", {"amount": 120, "merchant": "food"})
ok(r["status"] == 200, "add a payment")
ok(call("GET", "/api/suggest?text=ola")["data"]["category"] == "Travel", "typing 'ola' suggests Travel")
s = call("GET", "/api/summary")["data"]
ok(s["total"] == 120, "summary adds it up")
ok(len(call("GET", "/api/transactions?limit=10")["data"]) == 1, "list works with query strings")
ok(call("GET", "/api/nope")["status"] == 404, "unknown address is a clean 404")

# bank SMS captured on the phone, confirmed in the quick card
out = json.loads(L.sms("Rs 249.00 debited from a/c XX1234 to demo-shop@upi on 13-11-26. UPI Ref 1"))
ok(out["status"] == "pending" and out["amount"] == 249, "bank SMS becomes a pending entry")
info = call("GET", "/api/q/info?key=whatever")["data"]
ok(info["pending"] and info["pending"]["id"] == out["id"], "quick card sees the pending entry (no key needed on the phone)")
ok(call("POST", "/api/q/save", {"id": out["id"], "amount": 249, "merchant": "Demo Shop", "category": "Shopping"})["status"] == 200, "confirming from the quick card works")
ok(call("GET", "/api/pending")["data"] == [], "nothing left waiting")
ok(L.sms_ok("Rs 99 debited from a/c XX1 to x@upi") and not L.sms_ok("hello friend"), "sms_ok tells payments from chat")

# 3 months only, and credit card balance stays right
cid = call("POST", "/api/cards", {"name": "Test Credit", "kind": "credit", "last4": "5566", "credit_limit": 100000})["data"]["id"]
old = (T.replace(day=1) - dt.timedelta(days=100)).isoformat() + "T10:00"
recent = T.isoformat() + "T10:00"
for amt, when in ((5000, old), (700, recent)):
    db.ins("INSERT INTO transactions(user_id,amount,type,merchant,category,method,card_id,txn_date,source,status) VALUES(?,?,?,?,?,?,?,?,?,?)",
           (1, amt, "debit", "Shop", "Shopping", "credit", cid, when, "manual", "confirmed"))
db.run("INSERT INTO card_payments(user_id,card_id,amount,paid_on) VALUES(1,?,?,?)", (cid, 1000, old[:10]))
before = [c for c in call("GET", "/api/cards")["data"] if c["id"] == cid][0]["outstanding"]
pid = call("POST", "/api/ledger", {"person": "Amit", "kind": "lent", "amount": 800, "date": old[:10]})["status"]
n = core.purge_old(1)
after = [c for c in call("GET", "/api/cards")["data"] if c["id"] == cid][0]["outstanding"]
ok(before == after == 4700, f"card outstanding is unchanged by the purge ({before} -> {after})")
ok(n == 1 and db.q("SELECT COUNT(*) n FROM transactions WHERE amount=5000", (), True)["n"] == 0, "payments older than 3 months are deleted")
ok(db.q("SELECT COUNT(*) n FROM card_payments", (), True)["n"] == 0, "old card payments are deleted too")
ok(db.q("SELECT COUNT(*) n FROM transactions WHERE amount=700", (), True)["n"] == 1, "this month's payments stay")
ok(len(call("GET", "/api/people")["data"]) == 1 and call("GET", "/api/people")["data"][0]["balance"] == 800, "an old loan to a person is NOT deleted")
call("POST", "/api/cards/%d/payments" % cid, {"amount": 4700})
ok([c for c in call("GET", "/api/cards")["data"] if c["id"] == cid][0]["outstanding"] == 0, "paying the card after the purge clears it")
ok(json.loads(L.daily()) is not None, "daily job runs and returns alerts")

# --- bank SMS: saved automatically, announced twice only once ---
auto = json.loads(L.sms("Rs 310.00 debited from a/c XX1234 to swiggy@upi on 13-11-26. UPI Ref 77", True))
ok(auto["status"] == "confirmed" and auto["auto"] is True and auto["amount"] == 310, "auto mode saves the bank SMS straight away (no tap needed)")
ok(auto["category"] == "Food & Dining", "auto-saved entry is categorised (Swiggy is Food & Dining)")
twin = json.loads(L.sms("Rs 310.00 debited from a/c XX1234 to swiggy@upi. UPI Ref 77. Also reported by the UPI app", True))
ok(twin["dup"] is True and db.q("SELECT COUNT(*) n FROM transactions WHERE amount=310", (), True)["n"] == 1, "the same payment announced twice is saved once")
cr = json.loads(L.sms("Rs 5,000.00 credited to a/c XX1234 by SALARY on 13-11-26", True))
ok(cr["type"] == "credit" and cr["status"] == "confirmed", "money received is saved automatically too")
ask = json.loads(L.sms("Rs 61.00 debited from a/c XX1234 to chai-stall@upi", False))
ok(ask["status"] == "pending", "ask-first mode still waits for the tap")
ok(call("DELETE", "/api/transactions/%d" % auto["id"])["status"] == 200, "Undo (delete) works on an auto-saved entry")

# --- automatic reminders to people who owe you money ---
call("POST", "/api/settings", {"name": "Harshit"})
due_in = (T + dt.timedelta(days=2)).isoformat()
call("POST", "/api/ledger", {"person": "Ramu", "kind": "lent", "amount": 1500, "date": T.isoformat(), "due": due_in})
rid = [x for x in call("GET", "/api/people")["data"] if x["name"] == "Ramu"][0]["id"]
ok(call("POST", "/api/people/%d/contact" % rid, {"phone": "98765", "auto": True})["status"] == 422, "a short phone number is refused")
ok(call("POST", "/api/people/%d/contact" % rid, {"phone": "", "auto": True})["status"] == 422, "auto-remind needs a phone number")
ok(call("GET", "/api/reminders/people?days=3")["data"] == [], "nobody is reminded until you switch auto-remind on for them")
ok(call("POST", "/api/people/%d/contact" % rid, {"phone": "+91 98765-43210", "auto": True})["data"]["phone"] == "+919876543210", "phone number is tidied")
due = call("GET", "/api/reminders/people?days=3")["data"]
ok(len(due) == 1 and due[0]["name"] == "Ramu" and due[0]["days"] == 2, "Ramu is due in 2 days, so he is in today's list")
msg = due[0]["text"]
ok(all(w in msg for w in ("Hello Ramu", "Harshit", "Rs 1,500", "due on", "Thank you")) and "{" not in msg, "formal message is filled in: " + msg[:60] + "...")
ok(call("GET", "/api/reminders/people?days=1")["data"] == [], "not yet inside a 1-day window")
call("POST", "/api/reminders/people/sent", {"keys": [due[0]["key"]]})
ok(call("GET", "/api/reminders/people?days=3")["data"] == [], "once sent, the same reminder is not sent again")
call("POST", "/api/settings", {"remind_msg": "Hi {name}, {sender} here. Rs {amount} is pending since {date}. Please pay today. Thanks"})
ok(call("GET", "/api/people/%d/message" % rid)["data"]["text"].startswith("Hi Ramu, Harshit here. Rs 1,500"), "you can change the message and {name} {amount} {date} {sender} are filled in")
ok(call("GET", "/api/me")["data"]["remind_msg"].startswith("Hi {name}"), "the custom message is saved")
call("POST", "/api/settings", {"remind_msg": ""})
ok(call("GET", "/api/me")["data"]["remind_msg"].startswith("Hello {name}"), "empty message falls back to the formal one")
past = (T - dt.timedelta(days=9)).isoformat()
call("POST", "/api/ledger", {"person": "Sita", "kind": "lent", "amount": 700, "date": past, "due": past})
sid = [x for x in call("GET", "/api/people")["data"] if x["name"] == "Sita"][0]["id"]
call("POST", "/api/people/%d/contact" % sid, {"phone": "9123456780", "auto": True})
ov = [x for x in call("GET", "/api/reminders/people?days=3")["data"] if x["name"] == "Sita"]
ok(len(ov) == 1 and ov[0]["days"] == -9 and ov[0]["key"].endswith("late1"), "overdue people are reminded (then once a week)")

# --- interest, per-person on/off, how often ---
past30 = (T - dt.timedelta(days=30)).isoformat()
call("POST", "/api/ledger", {"person": "Meena", "kind": "lent", "amount": 10000, "date": past30})
mid = [x for x in call("GET", "/api/people")["data"] if x["name"] == "Meena"][0]["id"]
r = call("POST", "/api/people/%d/interest" % mid, {"rate": 9, "unit": "year"})["data"]
want = round(10000 * 0.09 / 365 * 30, 2)
ok(abs(r["interest"] - want) < 0.01 and r["principal"] == 10000, f"9% a year on Rs 10,000 for 30 days = Rs {want} interest (principal untouched)")
ok(call("POST", "/api/people/%d/interest" % mid, {"rate": 500, "unit": "year"})["status"] == 422, "silly interest is refused")
import core as _c
rows = db.q("SELECT id,kind,amount,date,rate,rate_unit,due,emi,emi_first FROM ledger WHERE person_id=?", (mid,))
i30 = _c.calc(rows, on=T)["interest"]; i60 = _c.calc(rows, on=T + dt.timedelta(days=30))["interest"]
ok(abs(i60 - 2 * i30) < 0.02, "interest is simple: it grows on the principal only, never on interest")
call("POST", "/api/ledger", {"person": "Meena", "kind": "received", "amount": 50, "date": T.isoformat()})
r2 = [x for x in call("GET", "/api/people")["data"] if x["id"] == mid][0]
ok(r2["principal"] == 10000 and abs(r2["interest"] - (want - 50)) < 0.02, "a part-payment clears interest first, principal stays")
call("POST", "/api/people/%d/contact" % mid, {"phone": "9000000001", "auto": True, "every": 7})
m = call("GET", "/api/people/%d/message" % mid)["data"]
ok(m["principal"] == 10000 and abs(m["interest"] - (want - 50)) < 0.02 and "9% per year" == m["rate"], "message info shows principal, interest and the rate")
ok("10,000 principal" in m["text"] and "interest up to today" in m["text"] and "Hello Meena" in m["text"], "interest line is added to the formal message: " + m["text"][-70:])
call("POST", "/api/settings", {"remind_msg": "Hi {name}: principal Rs {principal} + interest Rs {interest} = Rs {total} ({rate}). Last time: Rs {new_interest} new interest."})
m = call("GET", "/api/people/%d/message" % mid)["data"]["text"]
ok("principal Rs 10,000 + interest Rs" in m and "(9% per year)" in m and "= Rs 10,0" in m and "{" not in m, "your own message can use {principal} {interest} {total} {rate} {new_interest}")
call("POST", "/api/settings", {"remind_msg": ""})
ok([x for x in call("GET", "/api/reminders/people?days=3")["data"] if x["name"] == "Meena"] == [], "a payment made today counts as contact: no reminder for 7 days")
db.run("UPDATE people SET last_reminded=? WHERE id=?", ((T - dt.timedelta(days=30)).isoformat(), mid))
due = [x for x in call("GET", "/api/reminders/people?days=3")["data"] if x["name"] == "Meena"]
ok(len(due) == 1 and due[0]["total"] > 10000 and due[0]["key"].endswith(":e7"), "every-7-days person is reminded when 7+ days passed")
call("POST", "/api/reminders/people/sent", {"keys": [due[0]["key"]]})
ok([x for x in call("GET", "/api/reminders/people?days=3")["data"] if x["name"] == "Meena"] == [], "not again the same day")
db.run("UPDATE people SET last_reminded=? WHERE id=?", ((T - dt.timedelta(days=6)).isoformat(), mid))
ok([x for x in call("GET", "/api/reminders/people?days=3")["data"] if x["name"] == "Meena"] == [], "6 days later: still too soon for a 7-day rhythm")
db.run("UPDATE people SET last_reminded=? WHERE id=?", ((T - dt.timedelta(days=7)).isoformat(), mid))
db.run("DELETE FROM notif_log WHERE k LIKE ?", (f"pr{mid}:%",))        # (a real "7 days later" has a new date in its key)
d7 = [x for x in call("GET", "/api/reminders/people?days=3")["data"] if x["name"] == "Meena"]
ok(len(d7) == 1, "7 days later: reminded again, with the interest grown")
call("POST", "/api/people/%d/contact" % mid, {"phone": "9000000001", "auto": False, "every": 7})
ok([x for x in call("GET", "/api/reminders/people?days=3")["data"] if x["name"] == "Meena"] == [], "switch off for one person: no reminders for them")
ok(call("POST", "/api/people/%d/contact" % mid, {"phone": "9000000001", "auto": False, "every": 5})["status"] == 422, "only the offered rhythms are accepted")

# --- smart alerts and spreadsheet export ---
call("POST", "/api/budgets", {"category": "Food & Dining", "monthly_limit": 1000})
call("POST", "/api/transactions", {"amount": 850, "merchant": "Dominos", "category": "Food & Dining"})
al = call("GET", "/api/alerts/smart")["data"]
ok(len(al["budget"]) == 1 and "97%" in al["budget"][0]["title"] and "30 left" in al["budget"][0]["text"], "budget alert before the limit: " + al["budget"][0]["title"])
call("POST", "/api/reminders/people/sent", {"keys": [al["budget"][0]["key"]]})
ok(call("GET", "/api/alerts/smart")["data"]["budget"] == [], "the same budget alert is not repeated")
call("POST", "/api/transactions", {"amount": 300, "merchant": "Pizza", "category": "Food & Dining"})
al = call("GET", "/api/alerts/smart")["data"]
ok(len(al["budget"]) == 1 and "over budget" in al["budget"][0]["title"] and "270 over" in al["budget"][0]["text"], "budget alert when you go over: " + al["budget"][0]["text"])
wk = call("GET", "/api/alerts/smart?force=1")["data"]["weekly"]
ok(wk and wk["total"] >= 1150 and wk["top"] == "Food & Dining" and "Rs" in wk["title"], "weekly summary: " + wk["title"] + " / " + wk["text"][:50])
call("POST", "/api/reminders/people/sent", {"keys": [wk["key"]]})
ok(call("GET", "/api/alerts/smart?force=1")["data"]["weekly"] is None, "weekly summary is sent once a week")
csvf = call("GET", "/api/export/csv")["data"]
text = base64.b64decode(csvf["b64"]).decode("utf-8-sig")
ok(text.startswith("Date,Time,Type,Amount (Rs)") and "Dominos" in text and "Money out" in text and csvf["rows"] >= 2, "CSV export has a header and your payments")

# --- contacts: the number comes along when you lend ---
call("POST", "/api/ledger", {"person": "Kavya", "phone": "+91 98765 00011", "kind": "lent", "amount": 400, "date": T.isoformat()})
kv = [x for x in call("GET", "/api/people")["data"] if x["name"] == "Kavya"][0]
ok(kv["phone"] == "+919876500011", "lending to a picked contact saves their number for reminders")
call("POST", "/api/ledger", {"person": "Kavya", "phone": "9000000099", "kind": "lent", "amount": 100, "date": T.isoformat()})
ok([x for x in call("GET", "/api/people")["data"] if x["name"] == "Kavya"][0]["phone"] == "9000000099", "a number typed on a later loan replaces the old one (fixes reminders going to the wrong number)")
call("POST", "/api/ledger", {"person": "Kavya", "kind": "lent", "amount": 100, "date": T.isoformat()})
ok([x for x in call("GET", "/api/people")["data"] if x["name"] == "Kavya"][0]["phone"] == "9000000099", "a later loan with no number keeps the saved one")
call("POST", "/api/ledger", {"person": "Tara", "phone": "12", "kind": "lent", "amount": 50, "date": T.isoformat()})
ok([x for x in call("GET", "/api/people")["data"] if x["name"] == "Tara"][0]["phone"] == "", "a bad number is ignored")

# --- Weekly / monthly Wrap ---
w = call("GET", "/api/wrap")["data"]
ok(not w["empty"] and w["total"] > 1000 and w["top_cat"]["name"] == "Food & Dining" and len(w["weekdays"]) == 7, "wrap numbers: total Rs %s, top category %s" % (w["total"], w["top_cat"]["name"]))
need = ("total", "category", "habits", "money", "verdict")
ok(all(k in w["cards"] and w["cards"][k]["roast"] and w["cards"][k]["fact"] for k in need), "every wrap card has a plain fact and a roast")
ok(all("{" not in c["roast"] and "}" not in c["roast"] for c in w["cards"].values()), "no roast has an unfilled placeholder")
ok(w["cards"]["verdict"]["title"].startswith("The "), "personality verdict: " + w["cards"]["verdict"]["title"])
ok(call("GET", "/api/wrap")["data"]["cards"]["total"]["roast"] == w["cards"]["total"]["roast"], "same week + same numbers = same roast (no flicker between opens)")
ok(call("GET", "/api/wrap?period=month")["data"]["label"] == T.strftime("%B %Y"), "month wrap is labelled with the month")
db.run("DELETE FROM notif_log WHERE k LIKE ?", ("wk:%",))
wtxt = call("GET", "/api/alerts/smart?force=1")["data"]["weekly"]["text"]
ok("Tap for your Wrap" in wtxt and w["cards"]["total"]["roast"] in wtxt, "the Sunday notification carries the roast and invites you to open the Wrap")
import wrapstory as _W
for ch in (None, 45, 15, 0, -15, -50):
    r = _W.build({"seed": 3, "total": 900, "count": 5, "per_day": 128, "change": ch, "top_cat": {"name": "Travel", "amount": 500, "pct": 55, "count": 2}, "top_payee": {"name": "Ola", "count": 2, "amount": 400},
                  "biggest": {"amount": 4000, "merchant": "Amazon", "day": "Monday"}, "danger_day": {"i": 2, "amount": 500}, "weekend_pct": 70, "late_night": 4, "no_spend_days": 3,
                  "received": 0, "sent_friends": 0, "people_owe": 1500, "people_owe_n": 2})
    assert all("{" not in c["roast"] for c in r.values()), (ch, r["total"])
ok(True, "roast lines are well-formed for every spending trend (up big, up, same, down, down big, first week)")

# files
rep = call("GET", "/api/report?month=" + T.strftime("%Y-%m"))["data"]
pdf = base64.b64decode(rep["b64"])
ok(rep["__file__"] and pdf[:5] == b"%PDF-" and rep["name"].endswith(".pdf") and len(pdf) > 5000, f"PDF report is built on the phone ({len(pdf)//1024} KB)")
try:
    import pypdf, io as _io
    txt = "\n".join(pg.extract_text() for pg in pypdf.PdfReader(_io.BytesIO(pdf)).pages)
    need = ("STATEMENT OF ACCOUNT", "Opening balance", "Dr (Debit)", "Cr (Credit)", "Totals for the period", "Declaration", "CERTIFIED", "Account holder")
    ok(all(n in txt for n in need), "PDF is an account book: ledger with Dr / Cr / balance, totals, declaration, signature and seal")
    m = re.search(r"Totals for the period\s+([\d,]+\.\d\d)\s+([\d,]+\.\d\d)", txt)
    lo, hi = T.replace(day=1).isoformat(), (T.replace(day=28) + dt.timedelta(days=5)).replace(day=1).isoformat()
    want_dr = sum(float(r["amount"]) for r in db.q("SELECT amount FROM transactions WHERE user_id=1 AND type='debit' AND status='confirmed' AND txn_date>=? AND txn_date<?", (lo, hi)))
    want_cr = sum(float(r["amount"]) for r in db.q("SELECT amount FROM transactions WHERE user_id=1 AND type='credit' AND status='confirmed' AND txn_date>=? AND txn_date<?", (lo, hi)))
    ok(m and abs(float(m.group(1).replace(",", "")) - want_dr) < 0.01 and abs(float(m.group(2).replace(",", "")) - want_cr) < 0.01,
       f"Dr and Cr totals printed in the PDF match the database (Dr {want_dr:,.2f}, Cr {want_cr:,.2f})")
except ImportError:
    print("SKIP pypdf not installed: PDF text checks skipped")
ok(rep["name"] == "Transactions_" + T.strftime("%B_%Y") + ".pdf", "PDF file name is Transactions_<Month>_<Year>.pdf: " + rep["name"])
ex = call("GET", "/api/export")["data"]
ok(json.loads(base64.b64decode(ex["b64"])), "backup file is valid JSON")
ok(call("POST", "/api/data/clear", {"confirm": "ERASE"})["status"] == 200 and call("GET", "/api/summary")["data"]["total"] == 0, "erase all entries works")
we = call("GET", "/api/wrap")["data"]
ok(we["empty"] and we["cards"]["total"]["roast"] and we["cards"]["verdict"]["title"] == "The Ghost", "empty week gives a friendly Ghost wrap, no crash")

# nothing in the code needs a newer SQLite than old Android phones have
src = "".join(open(os.path.join(PYDIR, f)).read() for f in ("core.py", "db.py", "local_api.py"))
ok(not re.search(r"RETURNING|ON CONFLICT|\bFILTER \(WHERE|\bWINDOW\b|json_|->>", src), "no SQL that old Android SQLite cannot run")
# ---- message tones, lateness and auto-remind when lending ----
call("POST", "/api/settings", {"remind_tone": "pro"})
past9 = (T - dt.timedelta(days=9)).isoformat()
r = call("POST", "/api/ledger", {"person": "Tone Test", "kind": "lent", "amount": 1000, "date": past9, "due": (T - dt.timedelta(days=2)).isoformat(),
                                 "phone": "+91 98765 43210", "auto": True, "every": 7, "tone": "friend"})
ok(r["status"] == 200 and r["data"]["pid"], "lending can switch auto-remind on in one go")
pp = [x for x in call("GET", "/api/people")["data"] if x["name"] == "Tone Test"][0]
ok(pp["auto_remind"] == 1 and pp["remind_every"] == 7 and pp["remind_tone"] == "friend" and pp["phone"] == "+919876543210", "lend saved number, interval and tone")
mf = call("GET", "/api/people/%d/message" % pp["id"])["data"]["text"]
ok(mf.startswith("Hey Tone Test") and "2 days" in mf and "{" not in mf, "friend tone, 2 days late: " + mf[:70])
mp = call("GET", "/api/people/%d/message?tone=pro" % pp["id"])["data"]["text"]
ok(mp.startswith("Hello Tone Test") and "pending for 2 days" in mp, "professional tone on request: " + mp[:60])
mk = call("GET", "/api/people/%d/message?tone=firm" % pp["id"])["data"]["text"]
ok("overdue by 2 days" in mk, "strict tone: " + mk[:60])
db.run("UPDATE ledger SET due=? WHERE person_id=?", ((T - dt.timedelta(days=20)).isoformat(), pp["id"]))
mk = call("GET", "/api/people/%d/message?tone=firm" % pp["id"])["data"]["text"]
ok("20 days" in mk and "final reminder" in mk, "the later they are, the firmer the wording gets")
db.run("UPDATE ledger SET due=? WHERE person_id=?", ((T + dt.timedelta(days=10)).isoformat(), pp["id"]))
_m = call("GET", "/api/people/%d/message" % pp["id"])["data"]["text"]
ok("No rush" in _m, "not due yet: the friend tone is relaxed: " + _m)
ok(call("POST", "/api/ledger", {"person": "Bad Num", "kind": "lent", "amount": 10, "phone": "12ab"})["status"] == 422, "a bad number is refused with a clear message")
call("POST", "/api/ledger", {"person": "Tone Test", "kind": "lent", "amount": 50, "phone": "98111 22233"})
ok([x for x in call("GET", "/api/people")["data"] if x["name"] == "Tone Test"][0]["phone"] == "9811122233", "a new number typed for the same person replaces the old one")
# ---- hourly intervals, quiet hours, smart tone ----
import unittest.mock as _mock
hp = call("POST", "/api/ledger", {"person": "Hour Guy", "kind": "lent", "amount": 500, "date": (T - dt.timedelta(days=3)).isoformat(), "phone": "9000011122", "auto": True, "hours": 2, "tone": "auto"})
hid = hp["data"]["pid"]
hrow = [x for x in call("GET", "/api/people")["data"] if x["id"] == hid][0]
ok(hrow["remind_hours"] == 2 and hrow["remind_every"] == 0 and hrow["remind_tone"] == "auto" and hrow["last_reminded_at"], "lend saves an hourly interval and starts the clock now")
ok(call("POST", "/api/people/%d/contact" % hid, {"phone": "9000011122", "auto": True, "hours": 5})["status"] == 422, "only 1 to 4 hours are allowed")
_real = dt.datetime
def _at(h, mins_after_last=0):
    class FakeDT(_real):
        @classmethod
        def now(cls, tz=None):
            return _real.combine(_real.now().date(), _real.min.time()).replace(hour=h) + dt.timedelta(minutes=mins_after_last)
    return FakeDT
def _due_at(h, last_h):
    db.run("UPDATE people SET last_reminded_at=? WHERE id=?", (_real.combine(_real.now().date(), _real.min.time()).replace(hour=last_h).isoformat(), hid))
    with _mock.patch.object(core.dt, "datetime", _at(h)):
        return [x for x in core.people_due(1, 3) if x["pid"] == hid]
ok(_due_at(13, 12) == [], "1 hour after the last text, a 2-hourly person is not reminded yet")
ok(len(_due_at(14, 12)) == 1, "2 hours after the last text, the next one is due")
ok(_due_at(23, 20) == [] and _due_at(6, 2) == [], "nothing is sent between 9 pm and 8 am")
due_h = _due_at(15, 12)
ok(due_h and due_h[0]["key"].endswith(":h2"), "hourly reminders use their own key")
ok(due_h[0]["text"].startswith("Hey Hour Guy") and "{" not in due_h[0]["text"], "smart tone, no due date: friendly: " + due_h[0]["text"][:60])
for dd, want in ((2, "Hello"), (30, "overdue by")):
    db.run("UPDATE ledger SET due=? WHERE person_id=?", ((T - dt.timedelta(days=dd)).isoformat(), hid))
    mm = call("GET", "/api/people/%d/message" % hid)["data"]["text"]
    ok(want in mm, f"smart tone at {dd} days late: " + mm[:50])
db.run("UPDATE ledger SET due=? WHERE person_id=?", ((T + dt.timedelta(days=5)).isoformat(), hid))
ok(call("GET", "/api/people/%d/message" % hid)["data"]["text"].startswith("Hey"), "smart tone starts friendly")
call("POST", "/api/people/%d/contact" % hid, {"phone": "9000011122", "auto": True, "every": 1})
ok([x for x in call("GET", "/api/people")["data"] if x["id"] == hid][0]["remind_hours"] == 0, "switching to a daily interval clears the hourly one")
print("\nALL GOOD")
