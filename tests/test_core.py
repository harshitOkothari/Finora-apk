"""End-to-end test of the logic against a throwaway SQLite file:  python test_core.py"""
import datetime as dt
import os
import tempfile

import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "android", "app", "src", "main", "python"))
import db
db.set_path(os.path.join(tempfile.mkdtemp(), "t.db"))
import core
from core import Err

T = dt.date.today()
iso = lambda d: d.isoformat()
ok = lambda c, m: print(("OK   " if c else "FAIL ") + m) or (c or exit(1))


def raises(fn, code=None):
    try:
        fn()
    except Err as e:
        return code is None or e.code == code
    return False


# accounts
r = core.signup("A@x.com", "Orbit-Lamp-42", "Test User")
uid = r["user"]["id"]
ok(core.user_from_token(r["token"]) == uid, "signup + token")
ok(core.user_from_token(r["token"][:-3] + "abc") is None, "tampered token rejected")
ok(raises(lambda: core.signup("a@x.com", "Orbit-Lamp-42", "x"), 409), "duplicate email blocked")
ok(raises(lambda: core.signup("bad", "Orbit-Lamp-42", "x"), 422) and raises(lambda: core.signup("b@x.com", "short", "x"), 422), "email/password validation")
ok(all(raises(lambda p=p: core.signup("w@x.com", p, "x"), 422) for p in ("password1", "12345678", "aaaaaaaaaa", "qwerty123", "abcd1234")), "easy-to-guess passwords are refused")
ok(core.login("a@x.com", "Orbit-Lamp-42")["user"]["id"] == uid and raises(lambda: core.login("a@x.com", "nope"), 401), "login")
other = core.signup("b@x.com", "Orbit-Lamp-42", "Other")["user"]["id"]

# transactions + category suggestion
ok(core.suggest(uid, "food")["category"] == "Food & Dining", "typing 'food' -> Food & Dining")
core.add_txn(uid, {"amount": 450, "merchant": "Zomato", "method": "upi"})
core.add_txn(uid, {"amount": 200, "merchant": "Ramu", "method": "upi", "is_send": True})
core.add_txn(uid, {"amount": 5000, "type": "credit", "merchant": "Salary", "method": "upi"})
ok(raises(lambda: core.add_txn(uid, {"amount": 10, "txn_date": iso(T + dt.timedelta(days=5))}), 422), "future txn date blocked")
ok(raises(lambda: core.add_txn(uid, {"amount": 0}), 422), "zero amount blocked")
s = core.summary(uid)
ok(s["total"] == 650 and s["income"] == 5000, "summary totals")
ok({c["name"] for c in s["categories"]} == {"Food & Dining", "Friends & Family"}, "send lands in Friends & Family")
ok([p["name"] for p in s["payees"]] == ["Zomato", "Ramu"], "payee chart shows names (Zomato, Ramu)")
ok(len(s["daily"]) >= 28 and len(s["months"]) == 3 and sum(d["n"] for d in s["daily"]) == 2, "daily (with counts) + 3-month series")
ok(core.summary(other)["total"] == 0 and core.list_txns(other) == [], "users cannot see each other's data")

# typed names: shop vs person
ok(core.suggest(uid, "ola")["category"] == "Travel", "'ola' -> Travel (not Food)")
ok(core.suggest(uid, "Rahul Sharma")["person"] and not core.suggest(uid, "Rahul Sharma")["known"], "'Rahul Sharma' detected as a person")
ok(core.suggest(uid, "Ramu")["person_known"], "Ramu (someone you sent money to) is a known person")
ok(not core.suggest(uid, "Zomato")["person"] and not core.suggest(uid, "Sharma Traders")["person"], "shops are not people")
core.add_txn(uid, {"amount": 20, "merchant": "uber"})
ok(core.q("SELECT 1 FROM transactions WHERE merchant='Uber'", one=True) is not None, "'uber' is tidied to 'Uber'")

# debit card never added: still recorded; SMS auto-creates the card
tx = core.add_txn(uid, {"amount": 99, "merchant": "Chai", "method": "debit"})
cid0 = core.q("SELECT card_id FROM transactions WHERE id=?", (tx["id"],), True)["card_id"]
ok(cid0 is not None and core.q("SELECT name,kind FROM cards WHERE id=?", (cid0,), True)["name"] == "Debit card", "debit entry with no card added: a default Debit card is created")
tx2 = core.add_txn(uid, {"amount": 10, "merchant": "Tea", "method": "debit"})
ok(core.q("SELECT card_id FROM transactions WHERE id=?", (tx2["id"],), True)["card_id"] == cid0, "second debit entry reuses it (no duplicate cards)")
p = core.ingest_sms(uid, "Rs 300.00 debited from a/c XX4455 to swiggy@upi. UPI Ref 1")
ok(p["status"] == "pending" and p["merchant"] == "Swiggy", "SMS captured as pending")
p2 = core.ingest_sms(uid, "Spent Rs.1,299 on HDFC Bank Credit Card XX5566 at AMAZON on 12-NOV-26. Avl Limit: Rs.45,000")
c = core.cards(uid)
ok(any(x["last4"] == "5566" and x["kind"] == "credit" for x in c), "unknown credit card auto-created from SMS")
core.confirm_txn(uid, p2["id"], {"amount": 1299, "merchant": "Amazon", "method": "credit", "category": "Shopping", "card_id": p2["card_id"]})
ok(core.cards(uid)[0]["outstanding"] == 1299 or any(x["outstanding"] == 1299 for x in core.cards(uid)), "card outstanding after confirming")

# cards: typed due date
due = T + dt.timedelta(days=2)
cid = core.save_card(uid, {"name": "HDFC", "kind": "credit", "last4": "1234", "credit_limit": 50000, "due_date": iso(due)})["id"]
ok(raises(lambda: core.save_card(uid, {"name": "X", "kind": "credit", "due_date": "2026-02-31"}), 422), "invalid date (31 Feb) rejected")
core.add_txn(uid, {"amount": 2000, "merchant": "Myntra", "method": "credit", "card_id": cid})
al = core.alerts(uid)
ok(any(a["kind"] == "card" and a["days"] == 2 for a in al), "card bill alert 2 days before due")

# lending with interest
core.add_ledger(uid, {"person": "Ramu", "kind": "lent", "amount": 10000, "date": iso(T - dt.timedelta(days=60)), "rate": 2, "rate_unit": "month", "due": iso(T + dt.timedelta(days=1))})
pp = [x for x in core.people(uid) if x["name"] == "Ramu"][0]
ok(pp["principal"] == 10000 and abs(pp["interest"] - 400) < 1, f"2%/month for 60 days on 10000 = 400 (got {pp['interest']})")
ok(any(a["kind"] == "lend" and a["days"] == 1 for a in core.alerts(uid)), "lend repayment alert")
core.add_ledger(uid, {"person": "ramu", "kind": "received", "amount": pp["balance"]})
pp = [x for x in core.people(uid) if x["name"].lower() == "ramu"]
ok(len(pp) == 1 and abs(pp[0]["balance"]) < 0.01, "paying principal+interest settles to zero (same person, any case)")
core.add_ledger(uid, {"person": "Sita", "kind": "lent", "amount": 1000, "date": iso(T - dt.timedelta(days=400)), "rate": 12, "rate_unit": "year"})
ok(abs([x for x in core.people(uid) if x["name"] == "Sita"][0]["interest"] - 131.51) < 1, "12%/year simple interest over 400 days")

# split
t5 = core.add_txn(uid, {"amount": 900, "merchant": "Dominos", "method": "upi"})["id"]
core.split_txn(uid, t5, {"people": ["Amit", "amit", "Neha"], "include_me": True})
ok(core.q("SELECT share FROM transactions WHERE id=?", (t5,), True)["share"] == 300, "split: my share is 300 of 900 with 2 friends (duplicate name ignored)")

# reminders
core.add_reminder(uid, {"title": "Pay rent", "remind_on": iso(T + dt.timedelta(days=1)), "amount": 8000})
ok(raises(lambda: core.add_reminder(uid, {"title": "x", "remind_on": iso(T - dt.timedelta(days=1))}), 422), "past reminder date rejected")
ok(any(a["kind"] == "custom" for a in core.alerts(uid)), "custom reminder shows up")

# free plan keeps 3 months
old = core.shift(core.now_m(), -3)
ok(raises(lambda: core.summary(uid, old), 402), "4th month back is locked on free plan")
ok(core.summary(uid, core.shift(core.now_m(), -2))["total"] == 0, "2 months back is open")
core.q("SELECT 1")
core.run("UPDATE users SET plan='pro' WHERE id=?", (uid,))
ok(core.summary(uid, old)["month"] == old, "pro plan opens older months")
up = core.request_upgrade(core.me(uid), "please")
ok("upgrade" in up["subject"].lower() and core.q("SELECT COUNT(*) n FROM upgrade_requests", one=True)["n"] == 1, "upgrade request stored")

# recurring with a typed date
core.add_recurring(uid, {"name": "Netflix", "amount": 199, "date": iso(T), "method": "upi"})
ok(core.q("SELECT category FROM transactions WHERE merchant='Netflix'", one=True)["category"] == "Entertainment", "recurring posts + auto category")
# forgot password: works on your own computer without email (code shown in terminal), and with email
r1 = core.forgot("a@x.com")
ok(r1["dev"] and "a@x.com" in core.DEV_CODES, "forgot password with no email service: code is printed for local testing")
ok(raises(lambda: core.reset("a@x.com", "000000", "Fresh-Pass-77"), 401), "wrong reset code is refused")
old_tok = core.make_token(uid)
res = core.reset("a@x.com", core.DEV_CODES["a@x.com"], "Fresh-Pass-77")
ok(res["token"] and core.user_from_token(old_tok) is None, "right code sets the new password and signs out old sessions")
ok(core.login("a@x.com", "Fresh-Pass-77")["user"]["id"] == uid and raises(lambda: core.login("a@x.com", "Orbit-Lamp-42"), 401), "new password works, old one does not")
ok(raises(lambda: core.reset("a@x.com", core.DEV_CODES["a@x.com"], "Another-Pass-88"), 401), "a reset code works only once")
core.run("UPDATE users SET pw_salt=?, pw_hash=? WHERE id=?", (*(lambda s: (s, core._hp("Orbit-Lamp-42", s)))("ab12cd34ef56ab12"), uid))
sent = []
core.send_mail = lambda to, subj, body: sent.append((to, body)) or True
core.SMTP_USER, core.SMTP_PASS = "notes.piles@gmail.com", "app-password"
ok(core.forgot("a@x.com")["dev"] is False and sent and "Your Finora code is" in sent[0][1], "forgot password with email set up: code is emailed")
ok(core.forgot("nobody@x.com")["ok"] and len(sent) == 1, "unknown email gets the same answer and no email is sent")
core.SMTP_USER = core.SMTP_PASS = ""
ok(core.OWNER_EMAIL == "notes.piles@gmail.com", "contact / upgrade email defaults to notes.piles@gmail.com")

# monthly repayment plan
core.add_ledger(uid, {"person": "Meena", "kind": "lent", "amount": 12000, "date": iso(T - dt.timedelta(days=10)), "emi": 3000, "emi_first": iso(T + dt.timedelta(days=5))})
mm = [x for x in core.people(uid) if x["name"] == "Meena"][0]
ok(mm["emi"] == 3000 and mm["emi_next"] == iso(T + dt.timedelta(days=5)), "monthly plan: next payment is the first date")
ok(any(a["kind"] == "lend" and a["title"].startswith("Meena") and a["days"] == 5 and a["amount"] == 3000 for a in core.alerts(uid, 7)), "monthly plan alert shows the instalment amount")
core.add_ledger(uid, {"person": "Meena", "kind": "received", "amount": 3000})
mm = [x for x in core.people(uid) if x["name"] == "Meena"][0]
ok(mm["emi_next"] == iso(core.add_months(T + dt.timedelta(days=5), 1)), "after one instalment is paid, the next one moves a month on")
ok(raises(lambda: core.add_ledger(uid, {"person": "Z", "kind": "lent", "amount": 100, "emi": 50}), 422), "monthly plan needs a first date")

# stats extras
s = core.summary(uid)
ok(all("n" in c and "mx" in c for c in s["categories"]) and all("mx" in p for p in s["payees"]) and all("n" in m for m in s["methods"]), "stats carry counts and biggest payment for ranking")
ok(len(core.list_txns(uid, method="upi")) >= 1, "filter transactions by payment method")

# sessions: password reset and 'log out everywhere' kill old tokens
tk = core.make_token(other)
ok(core.user_from_token(tk) == other, "token valid")
core.logout_all(other)
ok(core.user_from_token(tk) is None, "log out everywhere invalidates old tokens")
ok(core.user_from_token(core.make_token(other)) == other, "a new token works")

# export + delete
ex = core.export_data(other)
ok("transactions" in ex and "pw_hash" not in str(ex), "data export has no password data")
core.add_txn(other, {"amount": 5, "merchant": "Tea"})
ok(raises(lambda: core.delete_account(other, {"password": "wrong-pass-1"}), 401), "delete needs the right password")
core.delete_account(other, {"password": "Orbit-Lamp-42"})
ok(core.q("SELECT COUNT(*) n FROM users WHERE id=?", (other,), one=True)["n"] == 0 and core.q("SELECT COUNT(*) n FROM transactions WHERE user_id=?", (other,), one=True)["n"] == 0, "account and all its data are gone")
ok(core.q("SELECT COUNT(*) n FROM users", one=True)["n"] == 1, "other users are untouched")

# contact form + erase my data
cuid = core.signup("contact@x.com", "Orbit-Lamp-42", "Cee")["user"]["id"]
_sent = []
_old_send, _old_u, _old_p = core.send_mail, core.SMTP_USER, core.SMTP_PASS
core.send_mail = lambda to, subj, body, reply_to=None: _sent.append((to, subj, reply_to)) or True
r = core.contact(cuid, {"message": "The chart is great, thanks"})
ok(r["saved"] and r["sent"] and _sent[0][0] == "notes.piles@gmail.com" and _sent[0][2] == "contact@x.com", "contact (logged in): saved, emailed to notes.piles@gmail.com, replies go to the user")
r = core.contact(None, {"message": "Hello from the welcome page", "email": "visitor@x.com"})
ok(r["sent"] and _sent[1][2] == "visitor@x.com", "contact (logged out): uses the visitor's email")
ok(raises(lambda: core.contact(None, {"message": "hi there friend"}), 422), "contact (logged out) without an email is refused")
ok(raises(lambda: core.contact(cuid, {"message": "hi"}), 422), "too-short message refused")
core.send_mail = lambda *a, **k: False
r = core.contact(cuid, {"message": "Still saved when email is down"})
ok(r["saved"] and not r["sent"], "if email is not set up the message is still saved (sent=false)")
for i in range(3):
    core.contact(cuid, {"message": f"message number {i} here"})
ok(raises(lambda: core.contact(cuid, {"message": "one more message please"}), 429), "more than 5 messages an hour is limited")
core.send_mail = _old_send
core.add_txn(cuid, {"amount": 10, "merchant": "Tea"}); core.save_card(cuid, {"name": "X", "kind": "credit"}); core.add_ledger(cuid, {"person": "Z", "kind": "lent", "amount": 5}); core.update_settings(cuid, {"goal": 500})
ok(raises(lambda: core.clear_data(cuid, {"confirm": "no"}), 422), "erase needs the word ERASE")
r = core.clear_data(cuid, {"confirm": "erase"})
ok(r["erased"] >= 3 and core.summary(cuid)["total"] == 0 and core.people(cuid) == [] and core.cards(cuid) == [] and core.me(cuid)["goal"] == 0, "erase removes payments, people, cards and the goal")
ok(core.login("contact@x.com", "Orbit-Lamp-42")["user"]["id"] == cuid, "after erase the account still works")
core.delete_account(cuid, {"password": "Orbit-Lamp-42"})

# --- database-backed rate limiting (works across separate server instances) ---
core.signup("rl@x.com", "Orbit-Lamp-42", "Rl")
for i in range(6):
    raises(lambda: core.login("rl@x.com", "wrong-pass-1"), 401)
ok(raises(lambda: core.login("rl@x.com", "Orbit-Lamp-42"), 429), "6 wrong logins lock the account for a minute, even with the right password")
ok(core.q("SELECT until FROM throttle WHERE k=?", ("rl@x.com",), True)["until"] > 0, "the lock is stored in the database, not in memory")
core.run("UPDATE throttle SET until=0 WHERE k=?", ("rl@x.com",))
ok(core.login("rl@x.com", "Orbit-Lamp-42")["new"] is False, "after the wait the right password works again")
ok(core.q("SELECT 1 FROM throttle WHERE k=?", ("rl@x.com",)) == [], "a good login clears the counter")
core.send_mail = lambda *a, **k: True
for i in range(5):
    core.forgot("rl@x.com")
ok(raises(lambda: core.forgot("rl@x.com"), 429), "more than 5 reset-code requests an hour are refused")
core.send_mail = _old_send
for i in range(5):
    raises(lambda: core.reset("rl@x.com", "000000", "Orbit-Lamp-43"), 401)
ok(raises(lambda: core.reset("rl@x.com", "000000", "Orbit-Lamp-43"), 429), "5 wrong reset codes lock reset for 2 minutes")

print("\nALL GOOD")
