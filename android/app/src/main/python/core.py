"""Finora business logic. No web framework in here, so it can be tested on its own. main.py only routes to these functions."""
import base64
import calendar
import datetime as dt
import hashlib
import hmac
import json
import os
import re
import secrets
import statistics
import time
import urllib.request

import db
from db import ins, q, run
from sms_parser import CATEGORIES, SEND_CAT, categorize, looks_person, parse_sms, tidy_name

OWNER_EMAIL = os.environ.get("OWNER_EMAIL", "notes.piles@gmail.com")      # upgrade requests and contact go here
GOOGLE_CLIENT_ID = os.environ.get("GOOGLE_CLIENT_ID", "")
RESEND_KEY = os.environ.get("RESEND_API_KEY", "")
FROM_EMAIL = os.environ.get("FROM_EMAIL", "Finora <onboarding@resend.dev>")
SMTP_USER = os.environ.get("SMTP_USER", "")            # e.g. notes.piles@gmail.com
SMTP_PASS = os.environ.get("SMTP_PASS", "")            # a Gmail "App password" (not your normal password)
SMTP_HOST = os.environ.get("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT = int(os.environ.get("SMTP_PORT", "587"))
DEV_CODES = {}                                         # reset codes, only filled when running on your own computer with no email set up
FREE_MONTHS = 3
SHARE = "COALESCE(share,amount)"
inr = lambda v: f"₹{v:,.0f}"


class Err(Exception):
    def __init__(self, code, msg):
        self.code, self.msg = code, msg


def _upsert(table, keys, col, vals):
    """Insert, or update when the key already exists. Plain UPDATE/INSERT so it also works on old Android SQLite versions."""
    w = " AND ".join(f"{k}=?" for k in keys)
    if q(f"SELECT 1 FROM {table} WHERE {w}", tuple(vals[:-1])):
        run(f"UPDATE {table} SET {col}=? WHERE {w}", (vals[-1],) + tuple(vals[:-1]))
    else:
        run(f"INSERT INTO {table}({','.join(keys)},{col}) VALUES({','.join('?' * (len(keys) + 1))})", tuple(vals))


# ---------- dates ----------
def today():
    return dt.date.today()


def now_m():
    return today().strftime("%Y-%m")


def shift(m, n):
    y, mo = map(int, m.split("-"))
    k = y * 12 + mo - 1 + n
    return f"{k // 12}-{k % 12 + 1:02d}"


def rng(m):
    return f"{m}-01", f"{shift(m, 1)}-01"


def valid_date(v, allow_future=True):
    """'YYYY-MM-DD' (or with time) -> date, else Err."""
    try:
        d = dt.date.fromisoformat(str(v)[:10])
    except ValueError:
        raise Err(422, "That is not a valid date")
    if not allow_future and d > today() + dt.timedelta(days=1):
        raise Err(422, "Future dates are not allowed")
    return d


# ---------- accounts ----------
def _secret():
    s = os.environ.get("SECRET_KEY")
    if s:
        return s.encode()
    if db.ON_VERCEL:
        return hashlib.sha256(("finora" + db.URL).encode()).digest()
    f = db.ROOT / ".secret"
    if not f.exists():
        f.write_text(secrets.token_hex(32))
    return f.read_text().encode()


def _hp(pw, salt):
    return hashlib.pbkdf2_hmac("sha256", pw.encode(), bytes.fromhex(salt), 150_000).hex()


def make_token(uid, days=30):
    tv = (q("SELECT tv FROM users WHERE id=?", (uid,), True) or {}).get("tv") or 0
    body = f"{uid}.{tv}.{int(time.time()) + days * 86400}"
    sig = hmac.new(_secret(), body.encode(), hashlib.sha256).hexdigest()[:32]
    return base64.urlsafe_b64encode(f"{body}.{sig}".encode()).decode()


def user_from_token(tok):
    try:
        uid, tv, exp, sig = base64.urlsafe_b64decode(tok.encode()).decode().split(".")
        good = hmac.new(_secret(), f"{uid}.{tv}.{exp}".encode(), hashlib.sha256).hexdigest()[:32]
        if hmac.compare_digest(sig, good) and int(exp) > time.time():
            u = q("SELECT tv FROM users WHERE id=?", (int(uid),), True)
            if u and (u["tv"] or 0) == int(tv):              # a password reset or "log out everywhere" bumps tv and kills old tokens
                return int(uid)
    except Exception:
        pass
    return None


def me(uid):
    u = q("SELECT * FROM users WHERE id=?", (uid,), True)
    if not u:
        raise Err(401, "locked")
    return u


def public_user(u):
    return {"id": u["id"], "email": u["email"], "name": u["name"], "plan": u["plan"], "goal": float(u["goal"] or 0), "device": u["device"],
            "has_pdf_pw": bool(u["pdf_pw"]), "has_password": bool(u["pw_hash"]), "sms_key": u["sms_key"], "remind_days": u["remind_days"], "email_remind": bool(u["email_remind"]),
            "free_months": FREE_MONTHS, "oldest": oldest_month(u),
            "remind_msg": (u.get("remind_msg") or "").strip() or DEFAULT_MSG, "default_msg": DEFAULT_MSG,
            "remind_tone": (u.get("remind_tone") or "").strip() or "pro", "tones": TONE_MSG, "tone_names": TONE_NAMES}


COMMON_PW = ("password", "12345678", "123456789", "qwertyui", "11111111", "iloveyou", "abcd1234", "qwerty123", "1q2w3e4r", "00000000", "admin123", "welcome1", "letmein1", "finora123", "passw0rd")


def check_password(pw, email=""):
    pw = pw or ""
    if len(pw) < 8:
        raise Err(422, "Password needs at least 8 characters")
    low = pw.lower()
    if any(w in low for w in COMMON_PW) or len(set(pw)) <= 2 or (email and low == email.lower()) or re.search(r"(0123|1234|2345|3456|4567|5678|6789|abcd|qwer)", low) and len(pw) < 12:
        raise Err(422, "That password is too easy to guess. Try a longer one, or mix in numbers and symbols.")


def _throttle(key):
    """Database-backed, so it holds across Vercel's separate server instances."""
    r = q("SELECT until FROM throttle WHERE k=?", (key,), True)
    if r and r["until"] > time.time():
        raise Err(429, f"Too many tries. Wait {int(r['until'] - time.time()) + 1}s")


def _hit(key, limit, lock):
    """Count one failed try; after `limit` tries the key is locked for `lock` seconds."""
    r = q("SELECT n FROM throttle WHERE k=?", (key,), True)
    n = (r["n"] if r else 0) + 1
    until = time.time() + lock if n >= limit else 0
    if n >= limit:
        n = 0
    if r:
        run("UPDATE throttle SET n=?, until=? WHERE k=?", (n, until, key))
    else:
        run("INSERT INTO throttle(k,n,until) VALUES(?,?,?)", (key, n, until))


def _clear(key):
    run("DELETE FROM throttle WHERE k=?", (key,))


def _fail(key):
    _hit(key, 6, 60)
    raise Err(401, "Wrong email or password")


def _new_user(email, name, pw="", sub=""):
    salt = secrets.token_hex(8)
    uid = ins("INSERT INTO users(email,name,pw_salt,pw_hash,google_sub,sms_key,created_at) VALUES(?,?,?,?,?,?,?)",
              (email, name, salt if pw else "", _hp(pw, salt) if pw else "", sub, secrets.token_urlsafe(12), dt.datetime.now().isoformat(timespec="seconds")))
    return uid


def signup(email, pw, name):
    email = (email or "").strip().lower()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise Err(422, "Enter a valid email")
    check_password(pw, email)
    if q("SELECT 1 FROM users WHERE email=?", (email,)):
        raise Err(409, "This email already has an account. Log in instead.")
    uid = _new_user(email, (name or "").strip()[:40] or email.split("@")[0], pw)
    return {"token": make_token(uid), "user": public_user(me(uid)), "new": True}


def login(email, pw):
    email = (email or "").strip().lower()
    _throttle(email)
    u = q("SELECT * FROM users WHERE email=?", (email,), True)
    if not u or not u["pw_hash"] or not hmac.compare_digest(_hp(pw or "", u["pw_salt"]), u["pw_hash"]):
        if u and not u["pw_hash"]:
            raise Err(401, "This account uses Google sign-in. Tap 'Continue with Google'.")
        _fail(email)
    _clear(email)
    return {"token": make_token(u["id"]), "user": public_user(u), "new": False}


def google_login(cred):
    if not GOOGLE_CLIENT_ID:
        raise Err(503, "Google sign-in is not set up on this server yet")
    try:
        with urllib.request.urlopen("https://oauth2.googleapis.com/tokeninfo?id_token=" + urllib.request.quote(cred or ""), timeout=8) as r:
            info = json.loads(r.read())
    except Exception:
        raise Err(401, "Google sign-in failed. Try again.")
    if info.get("aud") != GOOGLE_CLIENT_ID or info.get("email_verified") not in (True, "true"):
        raise Err(401, "Google sign-in failed. Try again.")
    email = info["email"].lower()
    u = q("SELECT * FROM users WHERE email=?", (email,), True)
    new = not u
    uid = u["id"] if u else _new_user(email, info.get("given_name") or info.get("name") or email.split("@")[0], sub=info.get("sub", ""))
    if u and not u["google_sub"]:
        run("UPDATE users SET google_sub=? WHERE id=?", (info.get("sub", ""), uid))
    return {"token": make_token(uid), "user": public_user(me(uid)), "new": new}


def mail_ready():
    return bool((SMTP_USER and SMTP_PASS) or RESEND_KEY)


def send_mail(to, subject, text, reply_to=None):
    """Gmail/SMTP if configured, otherwise Resend. Returns True when handed over to the mail server."""
    if SMTP_USER and SMTP_PASS:
        try:
            import smtplib
            import ssl
            from email.message import EmailMessage
            msg = EmailMessage()
            msg["From"], msg["To"], msg["Subject"] = f"Finora <{SMTP_USER}>", to, subject
            if reply_to:
                msg["Reply-To"] = reply_to
            msg.set_content(text)
            with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=12) as s:
                s.starttls(context=ssl.create_default_context())
                s.login(SMTP_USER, SMTP_PASS)
                s.send_message(msg)
            return True
        except Exception:
            return False
    if not RESEND_KEY:
        return False
    try:
        req = urllib.request.Request("https://api.resend.com/emails", method="POST",
                                     data=json.dumps({"from": FROM_EMAIL, "to": [to], "subject": subject, "text": text, **({"reply_to": reply_to} if reply_to else {})}).encode(),
                                     headers={"Authorization": "Bearer " + RESEND_KEY, "Content-Type": "application/json", "User-Agent": "finora"})
        urllib.request.urlopen(req, timeout=8)
        return True
    except Exception:
        return False


def forgot(email):
    """Sends a 6-digit code. With no email service and running on your own computer, the code is printed in the terminal instead,
    so password reset can still be tested. Same answer whether or not the email has an account."""
    email = (email or "").strip().lower()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise Err(422, "Enter a valid email")
    _throttle("f" + email)
    _hit("f" + email, 5, 3600)
    dev = not mail_ready() and not db.ON_VERCEL
    if not mail_ready() and not dev:
        raise Err(503, "Password reset email is not set up on this server yet. Please contact support.")
    u = q("SELECT * FROM users WHERE email=?", (email,), True)
    if u:
        code = f"{secrets.randbelow(10**6):06d}"
        run("UPDATE users SET reset_hash=?, reset_exp=? WHERE id=?", (hashlib.sha256((code + email).encode()).hexdigest(), time.time() + 900, u["id"]))
        if dev:
            DEV_CODES[email] = code
            print(f"\n  [Finora] Password reset code for {email}: {code}   (email is not set up, so it is shown here)\n", flush=True)
        elif not send_mail(email, "Your Finora reset code", f"Hi {u['name']},\n\nYour Finora code is {code}. It works for 15 minutes.\nIf you did not ask for this, you can ignore this email.\n"):
            raise Err(502, "We could not send the email. Please try again in a minute.")
    return {"ok": True, "dev": dev}


def reset(email, code, pw):
    email = (email or "").strip().lower()
    _throttle("r" + email)
    u = q("SELECT * FROM users WHERE email=?", (email,), True)
    check_password(pw, email)
    if not u or not u["reset_hash"] or u["reset_exp"] < time.time() or not hmac.compare_digest(hashlib.sha256(((code or "").strip() + email).encode()).hexdigest(), u["reset_hash"]):
        _hit("r" + email, 5, 120)
        raise Err(401, "That code is wrong or expired")
    salt = secrets.token_hex(8)
    run("UPDATE users SET pw_salt=?, pw_hash=?, reset_hash='', tv=COALESCE(tv,0)+1 WHERE id=?", (salt, _hp(pw, salt), u["id"]))
    return {"token": make_token(u["id"]), "user": public_user(me(u["id"]))}


def test_email(u):
    if not mail_ready():
        raise Err(503, "Email is not set up on this server yet")
    if not send_mail(u["email"], "Finora test email", f"Hi {u['name']},\n\nThis is a test. Your Finora email reminders are working.\n"):
        raise Err(502, "We could not send the email. Please try again.")
    return {"ok": True}


def contact(uid, b):
    """A message from the Contact sheet. Saved in the database and emailed to OWNER_EMAIL when email is set up. Works logged in or out."""
    msg = str(b.get("message") or "").strip()
    if len(msg) < 5:
        raise Err(422, "Please write a short message")
    if len(msg) > 2000:
        raise Err(422, "That message is too long (2000 characters at most)")
    u = q("SELECT * FROM users WHERE id=?", (uid,), True) if uid else None
    email = (u["email"] if u else str(b.get("email") or "")).strip().lower()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise Err(422, "Enter your email so we can reply")
    cutoff = (dt.datetime.now() - dt.timedelta(hours=1)).isoformat(timespec="seconds")
    if q("SELECT COUNT(*) n FROM contact_messages WHERE email=? AND created_at>?", (email, cutoff), True)["n"] >= 5:
        raise Err(429, "You have sent several messages already. Please try again in an hour.")
    ins("INSERT INTO contact_messages(user_id,email,message,created_at) VALUES(?,?,?,?)", (u["id"] if u else None, email, msg, dt.datetime.now().isoformat(timespec="seconds")))
    who = f"{u['name']} <{email}>" if u else email
    sent = send_mail(OWNER_EMAIL, f"Finora message from {email}", f"From: {who}\n\n{msg}\n", reply_to=email)
    return {"saved": True, "sent": sent}


CLEARABLE = ("cards", "transactions", "card_payments", "budgets", "recurring", "category_rules", "people", "ledger", "investments", "reminders", "notif_log")


def clear_data(uid, b):
    """Erase every entry but keep the account (handy after trying the app out)."""
    if str(b.get("confirm") or "").strip().upper() != "ERASE":
        raise Err(422, "Type ERASE to confirm")
    n = 0
    for t in CLEARABLE:
        n += q(f"SELECT COUNT(*) n FROM {t} WHERE user_id=?", (uid,), True)["n"]
        run(f"DELETE FROM {t} WHERE user_id=?", (uid,))
    run("UPDATE users SET goal=0 WHERE id=?", (uid,))
    return {"erased": n}


def logout_all(uid):
    run("UPDATE users SET tv=COALESCE(tv,0)+1 WHERE id=?", (uid,))
    return {"token": make_token(uid)}


TABLES = ("cards", "transactions", "card_payments", "budgets", "recurring", "category_rules", "people", "ledger", "investments", "reminders", "upgrade_requests")


def export_data(uid):
    u = me(uid)
    out = {"exported_at": dt.datetime.now().isoformat(timespec="seconds"), "account": {"email": u["email"], "name": u["name"], "plan": u["plan"], "created_at": u["created_at"]}}
    for t in TABLES:
        out[t] = q(f"SELECT * FROM {t} WHERE user_id=?", (uid,))
    return out


def delete_account(uid, b):
    u = me(uid)
    if u["pw_hash"]:
        if not hmac.compare_digest(_hp(str(b.get("password") or ""), u["pw_salt"]), u["pw_hash"]):
            raise Err(401, "That password is not right")
    elif str(b.get("confirm") or "").strip().lower() != u["email"]:
        raise Err(422, "Type your email address to confirm")
    for t in TABLES + ("notif_log",):
        run(f"DELETE FROM {t} WHERE user_id=?", (uid,))
    run("DELETE FROM users WHERE id=?", (uid,))
    return {"ok": True}


SETTABLE = ("name", "goal", "pdf_pw", "device", "remind_days", "email_remind", "remind_msg", "remind_tone")


def update_settings(uid, b):
    for k in SETTABLE:
        if k in b:
            v = b[k]
            if k == "goal":
                v = max(float(v or 0), 0)
            elif k == "remind_days":
                v = min(max(int(v or 3), 0), 14)
            elif k == "email_remind":
                v = 1 if v else 0
            elif k == "name":
                v = str(v).strip()[:40]
            elif k == "remind_tone":
                v = str(v) if str(v) in TONES + ("custom",) else "pro"
            elif k == "remind_msg":
                v = str(v or "").strip()[:320]
                if v == DEFAULT_MSG:
                    v = ""
                if "remind_tone" not in b:      # writing your own message means you want it used; clearing it goes back to Professional
                    run("UPDATE users SET remind_tone=? WHERE id=?", ("custom" if v else "pro", uid))
            run(f"UPDATE users SET {k}=? WHERE id=?", (v, uid))
    return public_user(me(uid))


# ---------- free plan: 3 months of history ----------
def purge_old(uid):
    """Finora keeps only the last FREE_MONTHS months of payments on the phone. Older payments are deleted.
    A card's unpaid balance is carried forward first, so its outstanding amount stays correct. People, loans, budgets and reminders are not touched."""
    cut = rng(shift(now_m(), -(FREE_MONTHS - 1)))[0]
    for c in q("SELECT id FROM cards WHERE user_id=?", (uid,)):
        spent = q("SELECT COALESCE(SUM(amount),0) t FROM transactions WHERE card_id=? AND type='debit' AND status='confirmed' AND txn_date<?", (c["id"], cut), True)["t"]
        paid = q("SELECT COALESCE(SUM(amount),0) t FROM card_payments WHERE card_id=? AND paid_on<?", (c["id"], cut), True)["t"]
        if spent or paid:
            run("UPDATE cards SET carry=COALESCE(carry,0)+? WHERE id=?", (spent - paid, c["id"]))
    n = q("SELECT COUNT(*) n FROM transactions WHERE user_id=? AND txn_date<?", (uid, cut), True)["n"]
    run("DELETE FROM card_payments WHERE user_id=? AND paid_on<?", (uid, cut))
    run("DELETE FROM transactions WHERE user_id=? AND txn_date<?", (uid, cut))
    run("DELETE FROM notif_log WHERE user_id=? AND day<?", (uid, cut))
    return n


def oldest_month(u):
    return "0000-00" if u["plan"] == "pro" else shift(now_m(), -(FREE_MONTHS - 1))


def check_month(u, m):
    if not re.fullmatch(r"\d{4}-\d{2}", m or ""):
        raise Err(422, "Bad month")
    if m < oldest_month(u):
        raise Err(402, "locked_history")


def request_upgrade(u, message=""):
    msg = (message or "").strip()[:500] or "I would like to upgrade."
    ins("INSERT INTO upgrade_requests(user_id,email,message,created_at) VALUES(?,?,?,?)", (u["id"], u["email"], msg, dt.datetime.now().isoformat(timespec="seconds")))
    body = f"Upgrade request\nName: {u['name']}\nEmail: {u['email']}\nUser id: {u['id']}\nPlan: {u['plan']}\n\nMessage: {msg}"
    sent = send_mail(OWNER_EMAIL, f"Finora upgrade request from {u['email']}", body, reply_to=u["email"])
    return {"sent": sent, "to": OWNER_EMAIL, "subject": f"Finora upgrade request from {u['email']}", "body": body}


# ---------- categories ----------
def rules(uid):
    return {r["keyword"]: r["category"] for r in q("SELECT keyword,category FROM category_rules WHERE user_id=?", (uid,))}


def suggest(uid, text):
    """Category for what the user typed, and whether it looks like a person (a friend) rather than a shop."""
    t = (text or "").strip()
    cat = categorize(t, rules(uid))
    low = t.lower()
    mine = bool(t) and bool(q("SELECT 1 FROM people WHERE user_id=? AND LOWER(name)=?", (uid, low), True) or
                            q("SELECT 1 FROM transactions WHERE user_id=? AND is_send=1 AND LOWER(merchant)=?", (uid, low), True))
    return {"category": cat, "known": cat != "Others", "person": mine or looks_person(t, cat), "person_known": mine}


def recent_payees(uid, n=6):
    rows = q("SELECT merchant, category, is_send, MAX(txn_date) d, COUNT(*) c FROM transactions WHERE user_id=? AND merchant!='' AND status='confirmed' AND type='debit' "
             "GROUP BY merchant, category, is_send ORDER BY d DESC LIMIT 40", (uid,))
    seen, out = set(), []
    for r in rows:
        k = r["merchant"].lower()
        if k not in seen:
            seen.add(k)
            out.append({"name": r["merchant"], "category": r["category"], "is_send": r["is_send"]})
    return out[:n]


# ---------- transactions ----------
def _card_for(uid, method, card_id):
    """Credit/debit payments are always tied to a card. If the user has none of that kind yet, we add a plain one (rename it later in Cards)."""
    if method not in ("credit", "debit"):
        return None
    if card_id and q("SELECT 1 FROM cards WHERE id=? AND user_id=? AND kind=?", (card_id, uid, method)):
        return card_id
    mine = q("SELECT id FROM cards WHERE user_id=? AND kind=? ORDER BY id", (uid, method))
    if mine:
        return mine[0]["id"]
    return ins("INSERT INTO cards(user_id,name,kind,last4) VALUES(?,?,?,?)", (uid, f"{method.title()} card", method, ""))


def clean(uid, t):
    amount = float(t.get("amount") or 0)
    typ, method = t.get("type", "debit"), t.get("method", "upi")
    if amount <= 0 or amount > 1e9 or typ not in ("debit", "credit") or method not in ("upi", "cash", "credit", "debit"):
        raise Err(422, "Check the amount and payment method")
    date = t.get("txn_date") or dt.datetime.now().isoformat(timespec="minutes")
    valid_date(date, allow_future=False)
    merchant = re.sub(r"\s+", " ", str(t.get("merchant") or "")).strip()[:60]
    if merchant.islower() or merchant.isupper():
        merchant = merchant.title()
    is_send = 1 if t.get("is_send") and typ == "debit" else 0
    cat = SEND_CAT if is_send else (t.get("category") if t.get("category") in CATEGORIES and t.get("category") != "Others" else categorize(merchant, rules(uid)))
    if merchant and cat != "Others" and not is_send:             # learn from the user's choice
        _upsert("category_rules", ("user_id", "keyword"), "category", (uid, merchant.lower(), cat))
    return dict(amount=amount, type=typ, merchant=merchant, category=cat, method=method, card_id=_card_for(uid, method, t.get("card_id")),
                txn_date=date, note=str(t.get("note") or "")[:200], is_send=is_send)


def add_txn(uid, t):
    c = clean(uid, t)
    return {"id": ins("INSERT INTO transactions(user_id,amount,type,merchant,category,method,card_id,txn_date,note,is_send) VALUES(?,?,?,?,?,?,?,?,?,?)",
                      (uid, c["amount"], c["type"], c["merchant"], c["category"], c["method"], c["card_id"], c["txn_date"], c["note"], c["is_send"]))}


def confirm_txn(uid, tid, t):
    if not q("SELECT 1 FROM transactions WHERE id=? AND user_id=?", (tid, uid)):
        raise Err(404, "Not found")
    c = clean(uid, t)
    run("UPDATE transactions SET amount=?,type=?,merchant=?,category=?,method=?,card_id=?,txn_date=?,note=?,is_send=?,status='confirmed' WHERE id=? AND user_id=?",
        (c["amount"], c["type"], c["merchant"], c["category"], c["method"], c["card_id"], c["txn_date"], c["note"], c["is_send"], tid, uid))
    return {"ok": True}


def list_txns(uid, month=None, card_id=None, category=None, payee=None, limit=50, method=None):
    u = me(uid)
    sql, args = "SELECT * FROM transactions WHERE user_id=? AND status='confirmed'", [uid]
    if month:
        check_month(u, month)
        sql += " AND txn_date>=? AND txn_date<?"
        args += list(rng(month))
    elif u["plan"] != "pro":
        sql += " AND txn_date>=?"
        args.append(rng(oldest_month(u))[0])
    if card_id:
        sql += " AND card_id=?"
        args.append(card_id)
    if category:
        sql += " AND category=? AND type='debit'"
        args.append(category)
    if payee:
        sql += " AND LOWER(merchant)=?"
        args.append(payee.lower())
    if method:
        sql += " AND method=? AND type='debit'"
        args.append(method)
    return q(sql + " ORDER BY txn_date DESC LIMIT ?", (*args, min(int(limit), 500)))


def del_txn(uid, tid):
    run("DELETE FROM ledger WHERE txn_id=? AND kind='split' AND user_id=?", (tid, uid))
    run("DELETE FROM transactions WHERE id=? AND user_id=?", (tid, uid))
    return {"ok": True}


def pending(uid):
    return q("SELECT * FROM transactions WHERE user_id=? AND status='pending' ORDER BY id", (uid,))


# ---------- cards ----------
def next_due(day):
    t = today()
    for add in (0, 1):
        k = t.year * 12 + t.month - 1 + add
        y, mo = k // 12, k % 12 + 1
        d = dt.date(y, mo, min(day, calendar.monthrange(y, mo)[1]))
        if d >= t:
            return d


def card_stats(uid, c):
    a, b = rng(now_m())
    one = lambda sql, *a_: q(sql, (c["id"], *a_), True)["t"]
    spent = (c.get("carry") or 0) + one("SELECT COALESCE(SUM(amount),0) t FROM transactions WHERE card_id=? AND type='debit' AND status='confirmed'")
    paid = one("SELECT COALESCE(SUM(amount),0) t FROM card_payments WHERE card_id=?")
    month = one("SELECT COALESCE(SUM(amount),0) t FROM transactions WHERE card_id=? AND type='debit' AND status='confirmed' AND txn_date>=? AND txn_date<?", a, b)
    out = max(spent - paid, 0)
    due = next_due(c["due_day"]) if c["due_day"] else None
    return {**c, "month_spent": month, "outstanding": out, "available": max(c["credit_limit"] - out, 0) if c["credit_limit"] else None,
            "due_date": due.isoformat() if due else None, "days_left": (due - today()).days if due else None}


def cards(uid):
    return [card_stats(uid, c) for c in q("SELECT * FROM cards WHERE user_id=? ORDER BY kind DESC, id", (uid,))]


def save_card(uid, c, cid=None):
    name, kind = str(c.get("name") or "").strip()[:40], c.get("kind", "credit")
    last4 = re.sub(r"\D", "", str(c.get("last4") or ""))
    if kind not in ("credit", "debit") or not name:
        raise Err(422, "Give the card a name")
    if last4 and len(last4) != 4:
        raise Err(422, "Enter exactly 4 digits")
    due_day = None
    if c.get("due_date"):
        due_day = valid_date(c["due_date"]).day
    if cid:
        run("UPDATE cards SET name=?,kind=?,last4=?,credit_limit=?,due_day=?,due_date=? WHERE id=? AND user_id=?",
            (name, kind, last4, float(c.get("credit_limit") or 0), due_day, c.get("due_date") or None, cid, uid))
        return {"id": cid}
    return {"id": ins("INSERT INTO cards(user_id,name,kind,last4,credit_limit,due_day,due_date) VALUES(?,?,?,?,?,?,?)",
                      (uid, name, kind, last4, float(c.get("credit_limit") or 0), due_day, c.get("due_date") or None))}


def del_card(uid, cid):
    run("UPDATE transactions SET card_id=NULL WHERE card_id=? AND user_id=?", (cid, uid))
    run("DELETE FROM card_payments WHERE card_id=? AND user_id=?", (cid, uid))
    run("DELETE FROM cards WHERE id=? AND user_id=?", (cid, uid))
    return {"ok": True}


def card_payments(uid, cid):
    return q("SELECT * FROM card_payments WHERE card_id=? AND user_id=? ORDER BY paid_on DESC", (cid, uid))


def pay_card(uid, cid, p):
    amt = float(p.get("amount") or 0)
    on = p.get("paid_on") or today().isoformat()
    valid_date(on, allow_future=False)
    if amt <= 0 or not q("SELECT 1 FROM cards WHERE id=? AND user_id=?", (cid, uid)):
        raise Err(422, "Check the amount")
    return {"id": ins("INSERT INTO card_payments(user_id,card_id,amount,paid_on,note) VALUES(?,?,?,?,?)", (uid, cid, amt, on, str(p.get("note") or "")[:100]))}


# ---------- SMS and the quick popup ----------
def user_by_key(key):
    u = q("SELECT * FROM users WHERE sms_key=?", (key or "x",), True) if key else None
    if not u:
        raise Err(401, "bad key")
    return u


def _match_or_make_card(uid, p, text):
    """Find the card by last 4 digits. If the user never added it, create it so the entry is still recorded against a card."""
    if p["method"] not in ("credit", "debit") or not p["last4"]:
        return None
    c = q("SELECT id,kind FROM cards WHERE user_id=? AND last4=?", (uid, p["last4"]), True)
    if c:
        return c
    kind = p["method"]
    cid = ins("INSERT INTO cards(user_id,name,kind,last4) VALUES(?,?,?,?)", (uid, f"{kind.title()} card", kind, p["last4"]))
    return {"id": cid, "kind": kind}


def parse_for(uid, text):
    p = parse_sms(text, rules(uid))
    if not p:
        raise Err(422, "No amount found in that message")
    if p["method"] in ("credit", "debit") and p["last4"]:
        c = q("SELECT id FROM cards WHERE user_id=? AND last4=?", (uid, p["last4"]), True)
        p["card_id"] = c["id"] if c else None
    return p


def ingest_sms(uid, text, auto=False):
    """A bank message arrived. Saved as 'pending' (waiting for your OK), or, with auto=True, saved straight away.
    The same payment announced twice (bank SMS + UPI app SMS) is saved only once."""
    p = parse_sms(text, rules(uid))
    if not p:
        raise Err(422, "No amount found in that message")
    same = q("SELECT * FROM transactions WHERE user_id=? AND source='sms' AND raw_sms=? AND txn_date>=? ORDER BY id DESC",
             (uid, text[:600], (dt.datetime.now() - dt.timedelta(days=1)).isoformat(timespec="minutes")), True)
    if same:
        return {**same, "person_hint": p["person_hint"], "dup": True, "auto": False}
    since = (dt.datetime.now() - dt.timedelta(minutes=6)).isoformat(timespec="minutes")
    twin = q("SELECT * FROM transactions WHERE user_id=? AND source='sms' AND amount=? AND type=? AND txn_date>=? ORDER BY id DESC", (uid, p["amount"], p["type"], since), True)
    if twin:
        return {**twin, "person_hint": p["person_hint"], "dup": True, "auto": False}
    card = _match_or_make_card(uid, p, text)
    tid = ins("INSERT INTO transactions(user_id,amount,type,merchant,category,method,card_id,txn_date,source,status,raw_sms) VALUES(?,?,?,?,?,?,?,?,'sms','pending',?)",
              (uid, p["amount"], p["type"], p["merchant"], p["category"], p["method"], card["id"] if card else None, dt.datetime.now().isoformat(timespec="minutes"), text[:600]))
    row = q("SELECT * FROM transactions WHERE id=?", (tid,), True)
    if auto:
        confirm_txn(uid, tid, {**row, "category": "", "is_send": bool(p["person_hint"]) and p["type"] == "debit"})
        row = q("SELECT * FROM transactions WHERE id=?", (tid,), True)
    return {**row, "person_hint": p["person_hint"], "dup": False, "auto": bool(auto)}


# ---------- people: lend, send, split, repay (with optional interest) ----------
KINDS = ("lent", "split", "received", "borrowed", "paid_back")


def person_id(uid, name):
    name = re.sub(r"\s+", " ", name or "").strip()[:40]
    if not name:
        raise Err(422, "Enter a name")
    r = q("SELECT id FROM people WHERE user_id=? AND LOWER(name)=?", (uid, name.lower()), True)
    return r["id"] if r else ins("INSERT INTO people(user_id,name) VALUES(?,?)", (uid, name))


def calc(rows, on=None):
    """Walk one person's entries in date order. Each 'lent' entry is its own loan with its own interest.
    Money they pay is used on the oldest loan first (interest, then principal). Interest stops once a loan is cleared.
    Returns principal + interest still owed (negative = you owe them), plus the earliest due date of an open loan."""
    on = on or today()
    loans, credit = [], 0.0

    def advance(d):
        for l in loans:
            if l["p"] > 0 and d > l["last"]:
                l["i"] += l["p"] * l["rpd"] * (d - l["last"]).days
            l["last"] = max(l["last"], d)

    def pay(x):
        nonlocal credit
        for l in loans:
            for f in ("i", "p"):
                u = min(x, l[f])
                l[f] -= u
                x -= u
        credit += x

    for e in sorted(rows, key=lambda r: (r["date"], r["id"])):
        d = dt.date.fromisoformat(e["date"][:10])
        advance(d)
        if e["kind"] in ("received", "borrowed"):
            pay(e["amount"])
        else:
            rate = float(e.get("rate") or 0) if e["kind"] == "lent" else 0
            rpd = rate / 100 / (30 if e.get("rate_unit") == "month" else 365)
            loan = {"p": e["amount"], "i": 0.0, "rpd": rpd, "last": d, "due": e.get("due") if e["kind"] == "lent" else None}
            if credit > 0:
                u = min(credit, loan["p"])
                loan["p"] -= u
                credit -= u
            loans.append(loan)
    advance(on)
    p, i = sum(l["p"] for l in loans), sum(l["i"] for l in loans)
    dues = [l["due"] for l in loans if l["p"] > 0.5 and l["due"]]
    return {"principal": round(p, 2), "interest": round(i, 2), "balance": round(p + i - credit, 2), "due": min(dues) if dues else None}


def people(uid):
    out = []
    for p in q("SELECT * FROM people WHERE user_id=? ORDER BY name", (uid,)):
        rows = q("SELECT id,kind,amount,date,rate,rate_unit,due,emi,emi_first FROM ledger WHERE person_id=? AND user_id=?", (p["id"], uid))
        emi, nxt = next_emi(rows)
        c = calc(rows)
        out.append({**p, **c, "emi": emi, "emi_next": nxt if c["balance"] > 0.5 else None, "last": max((r["date"] for r in rows), default=None), "n": len(rows)})
    return out


DEFAULT_MSG = ("Hello {name}, this is a gentle reminder from {sender} regarding the pending amount of Rs {amount}, "
               "due on {date}. Kindly arrange the payment at your earliest convenience. Thank you.")
INTEREST_LINE = " This includes Rs {principal} principal and Rs {interest} interest up to today."
PHONE_RX = re.compile(r"^\+?\d{10,13}$")

# Message tones. Each tone has one wording per stage, so the text gets firmer the later the person is.
# stages: early (no date or more than 3 days away), soon (1 to 3 days), due (today), late (1 to 7 days late), later (more than 7 days late)
TONES = ("friend", "pro", "firm", "auto")
TONE_NAMES = {"friend": "Friend", "pro": "Professional", "firm": "Strict", "auto": "Smart", "custom": "My own"}
TONE_MSG = {
    "friend": {
        "early": "Hey {name}, {sender} here. Just a small reminder about the Rs {amount} you owe me. No rush, whenever you can.",
        "soon": "Hey {name}, {sender} here. Rs {amount} is due on {date}. Please keep it ready, thanks!",
        "due": "Hey {name}, {sender} here. Today is the day for the Rs {amount}. Send it when you get a minute, thanks!",
        "late": "Hey {name}, {sender} here. The Rs {amount} was due on {date}, it has been {late} days. Can you send it today? Thanks.",
        "later": "Hey {name}, it has been {late} days since the Rs {amount} was due. I need it back now, please send it today and let me know.",
    },
    "pro": {
        "early": "Hello {name}, this is a gentle reminder from {sender} regarding the pending amount of Rs {amount}. Kindly arrange the payment at your convenience. Thank you.",
        "soon": "Hello {name}, this is a reminder from {sender} that Rs {amount} is due on {date}. Kindly arrange the payment on time. Thank you.",
        "due": "Hello {name}, Rs {amount} payable to {sender} is due today ({date}). Kindly make the payment today. Thank you.",
        "late": "Hello {name}, the payment of Rs {amount} to {sender}, due on {date}, is pending for {late} days. Kindly clear it at the earliest. Thank you.",
        "later": "Hello {name}, the payment of Rs {amount} to {sender} is overdue by {late} days. Kindly clear it immediately and confirm once done.",
    },
    "firm": {
        "early": "{name}, this is {sender}. Rs {amount} is pending with you. Please plan to repay it on time.",
        "soon": "{name}, this is {sender}. Rs {amount} falls due on {date}. It must be paid on that date.",
        "due": "{name}, Rs {amount} is due today. Pay {sender} today without fail.",
        "late": "{name}, Rs {amount} to {sender} is overdue by {late} days (due {date}). Pay it today.",
        "later": "{name}, Rs {amount} to {sender} is overdue by {late} days. This is a final reminder: pay in full now or call me today.",
    },
}
# "Smart": friendly while they are on time, professional once late, strict when very late
TONE_MSG["auto"] = {"early": TONE_MSG["friend"]["early"], "soon": TONE_MSG["friend"]["soon"], "due": TONE_MSG["friend"]["due"],
                    "late": TONE_MSG["pro"]["late"], "later": TONE_MSG["firm"]["later"]}


def norm_phone(v):
    """One clean form for any phone number typed or picked from contacts: digits only, with a leading + kept. 10-digit Indian numbers stay 10-digit."""
    s = re.sub(r"[^\d+]", "", str(v or ""))
    if s.startswith("+"):
        s = "+" + re.sub(r"\D", "", s)
    elif s.startswith("00") and len(s) > 12:
        s = "+" + s[2:]
    elif len(s) == 12 and s.startswith("91"):
        s = "+" + s
    elif len(s) == 11 and s.startswith("0"):
        s = s[1:]
    return s


def stage_of(left):
    """left = days until the date (negative once late; None when there is no date)."""
    if left is None or left > 3:
        return "early"
    if left > 0:
        return "soon"
    if left == 0:
        return "due"
    return "late" if -left <= 7 else "later"


EVERY_OK = (0, 1, 2, 3, 4, 7, 14, 15, 30)   # days between reminders; 0 = only around the due date
HOURS_OK = (0, 1, 2, 3, 4)                   # hours between reminders (instead of days). Texts are never sent between 9 pm and 8 am
QUIET = (21, 8)


def set_contact(uid, pid, b):
    """Save a person's phone number, whether Finora may remind them by itself, and how often."""
    if not q("SELECT 1 FROM people WHERE id=? AND user_id=?", (pid, uid)):
        raise Err(404, "Not found")
    phone = norm_phone(b.get("phone"))
    if phone and not PHONE_RX.match(phone):
        raise Err(422, "Enter a valid phone number, 10 to 13 digits")
    if b.get("auto") and not phone:
        raise Err(422, "Add their phone number first")
    auto = 1 if b.get("auto") and phone else 0
    every = int(b.get("every") or 0)
    if every not in EVERY_OK:
        raise Err(422, "Choose how often to remind")
    hours = int(b.get("hours") or 0)
    if hours not in HOURS_OK:
        raise Err(422, "Choose how often to remind")
    if hours:
        every = 0
    tone = str(b.get("tone") or "")
    if tone not in TONES + ("custom", ""):
        tone = ""
    old = q("SELECT auto_remind, remind_hours FROM people WHERE id=? AND user_id=?", (pid, uid), True)
    if auto and hours and (not old["auto_remind"] or int(old.get("remind_hours") or 0) != hours):
        run("UPDATE people SET last_reminded_at=? WHERE id=? AND user_id=?", (dt.datetime.now().isoformat(timespec="seconds"), pid, uid))     # the first hourly text comes one interval from now
    run("UPDATE people SET phone=?, auto_remind=?, remind_every=?, remind_hours=?, remind_tone=? WHERE id=? AND user_id=?", (phone, auto, every, hours, tone, pid, uid))
    return {"ok": True, "phone": phone, "auto": bool(auto), "every": every, "hours": hours, "tone": tone}


def set_interest(uid, pid, rate, unit):
    """Interest you charge this person, as a percentage of the principal still owed (simple interest, never on interest).
    Applies to every amount you lent them, counted from the day you lent it, and stops for a loan once it is paid back."""
    if not q("SELECT 1 FROM people WHERE id=? AND user_id=?", (pid, uid)):
        raise Err(404, "Not found")
    try:
        rate = float(rate or 0)
    except (TypeError, ValueError):
        raise Err(422, "Enter the interest as a number, like 9")
    if rate < 0 or rate > 100:
        raise Err(422, "Interest must be between 0 and 100")
    unit = "year" if unit == "year" else "month"
    run("UPDATE ledger SET rate=?, rate_unit=? WHERE person_id=? AND user_id=? AND kind='lent'", (rate, unit, pid, uid))
    return next(x for x in people(uid) if x["id"] == pid)


def _pretty_date(iso):
    d = dt.date.fromisoformat(iso[:10])
    return f"{d.day} {d.strftime('%b %Y')}"


def _n(x):
    return f"{x:,.0f}" if abs(x - round(x)) < 0.005 else f"{x:,.2f}"


def _info(uid, p):
    """Everything a reminder can say about one person, worked out as of today."""
    rows = q("SELECT id,kind,amount,date,rate,rate_unit,due,emi,emi_first FROM ledger WHERE person_id=? AND user_id=?", (p["id"], uid))
    loan = next((r for r in rows if r["kind"] == "lent" and (r.get("rate") or 0) > 0), None)
    since = p.get("last_reminded")
    new_i = p["interest"] - (calc(rows, on=dt.date.fromisoformat(since[:10]))["interest"] if since else 0)
    amount = min(p["emi"], p["balance"]) if p.get("emi_next") and p.get("emi") else p["balance"]
    return {"amount": max(amount, 0), "principal": p["principal"], "interest": p["interest"], "total": max(p["balance"], 0),
            "new_interest": max(new_i, 0), "rate": f"{loan['rate']:g}% per {loan['rate_unit']}" if loan else "", "rate_value": loan["rate"] if loan else 0, "rate_unit": loan["rate_unit"] if loan else "year",
            "days": (today() - dt.date.fromisoformat(since[:10])).days if since else None, "date": p.get("emi_next") or p.get("due"),
            "tone": (p.get("remind_tone") or "").strip()}


def render_msg(uid, name, info, tone=None):
    """Fills the message with the person's name, amounts and date. The wording follows the tone (friend, professional, strict) and how late the
    person is. A message you wrote yourself ("My own") is used as typed. When interest is running, a short line with the principal and interest is added."""
    u = me(uid)
    own = (u.get("remind_msg") or "").strip()
    tone = tone or info.get("tone") or (u.get("remind_tone") or "").strip() or "pro"
    date = info["date"]
    left = (dt.date.fromisoformat(date[:10]) - today()).days if date else None
    if tone == "custom":
        t = own or DEFAULT_MSG
    else:
        t = TONE_MSG.get(tone, TONE_MSG["pro"])[stage_of(left)]
    if info["interest"] > 0.5 and "{interest}" not in t and "{total}" not in t:
        t += INTEREST_LINE
    late = max(-left, 0) if left is not None else 0
    vals = {"{name}": name, "{sender}": u["name"] or "me", "{amount}": _n(info["amount"]), "{principal}": _n(info["principal"]), "{interest}": _n(info["interest"]),
            "{total}": _n(info["total"]), "{new_interest}": _n(info["new_interest"]), "{rate}": info["rate"] or "no interest",
            "{late}": str(late), "{date}": _pretty_date(date) if date else _pretty_date(today().isoformat())}
    for k, v in vals.items():
        t = t.replace(k, v)
    return t


def people_due(uid, days=3, auto_only=True):
    """People who owe you money and should get a reminder now, with the message ready to send.
    Per person you choose how often: only around the due date (before it, on it, then weekly while late), or every N days.
    Each reminder is returned once."""
    out = []
    for p in people(uid):
        if auto_only and not (p.get("auto_remind") and p.get("phone")):
            continue
        if p["balance"] <= 0.5:
            continue
        info = _info(uid, p)
        date, every, hours = info["date"], int(p.get("remind_every") or 0), int(p.get("remind_hours") or 0)
        left = (dt.date.fromisoformat(date[:10]) - today()).days if date else None
        now = dt.datetime.now()
        if hours:
            if auto_only and (now.hour >= QUIET[0] or now.hour < QUIET[1]):
                continue                                         # no texts at night
            since = p.get("last_reminded_at")
            if since and (now - dt.datetime.fromisoformat(since)).total_seconds() < hours * 3600 - 60:
                continue
            key = f"pr{p['id']}:{now:%Y%m%d%H}:h{hours}"
        elif every:
            start = p.get("last_reminded") or p.get("last") or today().isoformat()
            if (today() - dt.date.fromisoformat(start[:10])).days < every:
                continue
            key = f"pr{p['id']}:{today().isoformat()}:e{every}"
        else:
            if not date or left > days:
                continue
            stage = "due" if left == 0 else "pre" if left > 0 else f"late{(-left - 1) // 7}"
            key = f"pr{p['id']}:{date[:10]}:{stage}"
        if auto_only and q("SELECT 1 FROM notif_log WHERE user_id=? AND k=?", (uid, key)):
            continue
        out.append({"pid": p["id"], "name": p["name"], "phone": p.get("phone") or "", "amount": round(info["amount"], 2), "principal": info["principal"],
                    "interest": info["interest"], "total": info["total"], "date": date[:10] if date else None, "days": left, "key": key,
                    "text": render_msg(uid, p["name"], info)})
    return out


def mark_sent(uid, keys):
    """Remember that these reminders went out (so they are not sent twice) and when each person was last reminded."""
    for k in keys or []:
        k = str(k)[:80]
        if k.startswith(("pr", "bg", "wk")) and not q("SELECT 1 FROM notif_log WHERE user_id=? AND k=?", (uid, k)):
            run("INSERT INTO notif_log(user_id,k,day) VALUES(?,?,?)", (uid, k, today().isoformat()))
            m = re.match(r"pr(\d+):", k)
            if m:
                run("UPDATE people SET last_reminded=?, last_reminded_at=? WHERE id=? AND user_id=?", (today().isoformat(), dt.datetime.now().isoformat(timespec="seconds"), int(m.group(1)), uid))
    return {"ok": True}


def budget_alerts(uid):
    """Categories that crossed 80% or 100% of this month's budget and have not been announced yet."""
    m, out = now_m(), []
    for b in budgets(uid, m):
        lim, spent = b["limit"] or 0, b["spent"] or 0
        if lim <= 0:
            continue
        pct = spent / lim * 100
        for t in (100, 80):
            if pct >= t:
                key = f"bg:{b['category']}:{m}:{t}"
                if not q("SELECT 1 FROM notif_log WHERE user_id=? AND k=?", (uid, key)):
                    over = t == 100
                    out.append({"key": key, "title": f"{b['category']}: over budget" if over else f"{b['category']}: {int(pct)}% of budget used",
                                "text": f"Rs {_n(spent)} of Rs {_n(lim)} spent this month." + (f" Rs {_n(spent - lim)} over." if over and spent > lim else f" Rs {_n(lim - spent)} left." if not over else "")})
                break                                       # only the highest level that was crossed
    return out


def weekly_summary(uid, force=False):
    """On Sundays: what you spent in the last 7 days, compared with the 7 before, and where most of it went."""
    t = today()
    if t.weekday() != 6 and not force:
        return None
    key = f"wk:{t.isocalendar()[0]}-{t.isocalendar()[1]}"
    if q("SELECT 1 FROM notif_log WHERE user_id=? AND k=?", (uid, key)):
        return None

    def week(a, b):
        return q(f"SELECT category, SUM({SHARE}) t, COUNT(*) n FROM transactions WHERE user_id=? AND type='debit' AND status='confirmed' AND category!=? AND txn_date>=? AND txn_date<? GROUP BY category ORDER BY t DESC",
                 (uid, SEND_CAT, a.isoformat(), b.isoformat()))
    cur, prev = week(t - dt.timedelta(days=6), t + dt.timedelta(days=1)), week(t - dt.timedelta(days=13), t - dt.timedelta(days=6))
    total, before = sum(r["t"] for r in cur), sum(r["t"] for r in prev)
    if total <= 0:
        return None
    change = "" if before <= 0 else (f" That is {abs(round((total - before) / before * 100))}% " + ("more" if total > before else "less") + " than last week.")
    return {"key": key, "title": f"This week: Rs {_n(total)} spent", "total": round(total, 2), "top": cur[0]["category"],
            "text": f"Most went on {cur[0]['category']} (Rs {_n(cur[0]['t'])}).{change} {wrap(uid, 'week')['cards']['total']['roast']} Tap for your Wrap."}


def wrap(uid, period="week"):
    """Data for the Wrap story. period is 'week' (last 7 days) or 'month' (this month so far)."""
    import wrapstory as W
    t = today()
    if period == "month":
        a = t.replace(day=1)
        pa = (a - dt.timedelta(days=1)).replace(day=1)
        pb, span, label = a, (t - a).days + 1, a.strftime("%B %Y")
    else:
        a, span = t - dt.timedelta(days=6), 7
        pa, pb, label = t - dt.timedelta(days=13), a, f"{a.day} {a.strftime('%b')} to {t.day} {t.strftime('%b')}"
    b = t + dt.timedelta(days=1)
    rows = q("SELECT COALESCE(share,amount) s, amount, type, merchant, category, txn_date FROM transactions WHERE user_id=? AND status='confirmed' AND txn_date>=? AND txn_date<?",
             (uid, a.isoformat(), b.isoformat()))
    spend = [r for r in rows if r["type"] == "debit" and r["category"] != SEND_CAT]
    total = sum(r["s"] for r in spend)
    prev = q("SELECT COALESCE(SUM(COALESCE(share,amount)),0) t FROM transactions WHERE user_id=? AND type='debit' AND status='confirmed' AND category!=? AND txn_date>=? AND txn_date<?",
             (uid, SEND_CAT, pa.isoformat(), pb.isoformat()), True)["t"]
    cats, payees, wd, days_with = {}, {}, [0.0] * 7, set()
    for r in spend:
        cats.setdefault(r["category"] or "Others", [0.0, 0])
        cats[r["category"] or "Others"][0] += r["s"]
        cats[r["category"] or "Others"][1] += 1
        if (r["merchant"] or "").strip():
            e = payees.setdefault(r["merchant"].strip(), [0, 0.0])
            e[0] += 1
            e[1] += r["s"]
        d = dt.datetime.fromisoformat(r["txn_date"])
        wd[d.weekday()] += r["s"]
        days_with.add(d.date())
    clist = sorted(([n, v[0], v[1]] for n, v in cats.items()), key=lambda x: -x[1])
    top_cat = {"name": clist[0][0], "amount": round(clist[0][1], 2), "count": clist[0][2], "pct": round(clist[0][1] / total * 100)} if clist and total > 0 else None
    pl = sorted(([n, v[0], v[1]] for n, v in payees.items()), key=lambda x: (-x[1], -x[2]))
    big = max(spend, key=lambda r: r["s"], default=None)
    late = sum(1 for r in spend if dt.datetime.fromisoformat(r["txn_date"]).hour >= 23 or dt.datetime.fromisoformat(r["txn_date"]).hour < 5)
    dmax = max(range(7), key=lambda i: wd[i]) if total > 0 else None
    owing = [p for p in people(uid) if p["balance"] > 0.5]
    d = {"seed": int(t.strftime("%G%V")) + int(total) + len(spend), "total": round(total, 2), "count": len(spend), "per_day": total / span,
         "change": None if prev <= 0 else round((total / prev - 1) * 100), "top_cat": top_cat,
         "top_payee": {"name": pl[0][0], "count": pl[0][1], "amount": round(pl[0][2], 2)} if pl else None,
         "biggest": {"amount": round(big["s"], 2), "merchant": big["merchant"] or "", "day": DAYNAMES[dt.datetime.fromisoformat(big["txn_date"]).weekday()]} if big else None,
         "danger_day": {"i": dmax, "amount": round(wd[dmax], 2)} if dmax is not None and wd[dmax] > 0 else None,
         "weekend_pct": round((wd[5] + wd[6]) / total * 100) if total > 0 else 0, "late_night": late, "no_spend_days": max(span - len(days_with), 0),
         "received": round(sum(r["amount"] for r in rows if r["type"] == "credit"), 2), "sent_friends": round(sum(r["amount"] for r in rows if r["type"] == "debit" and r["category"] == SEND_CAT), 2),
         "people_owe": round(sum(p["balance"] for p in owing), 2), "people_owe_n": len(owing)}
    cards = W.build(d)
    return {"period": period, "label": label, "empty": len(spend) == 0, "total": d["total"], "count": d["count"], "change": d["change"], "per_day": round(d["per_day"], 2),
            "categories": [{"name": n, "amount": round(v, 2), "pct": round(v / total * 100)} for n, v, _ in clist[:4]] if total > 0 else [],
            "weekdays": [{"d": W.DAYS[i], "amount": round(wd[i], 2)} for i in range(7)], "danger": d["danger_day"]["i"] if d["danger_day"] else None,
            "top_cat": top_cat, "top_payee": d["top_payee"], "biggest": d["biggest"], "late_night": late, "no_spend_days": d["no_spend_days"], "weekend_pct": d["weekend_pct"],
            "received": d["received"], "sent_friends": d["sent_friends"], "people_owe": d["people_owe"], "people_owe_n": d["people_owe_n"], "cards": cards}


DAYNAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def smart_alerts(uid, force_weekly=False):
    return {"budget": budget_alerts(uid), "weekly": weekly_summary(uid, force_weekly)}


def export_csv(uid, month=None):
    """Your payments as a spreadsheet file (opens in Excel and Google Sheets)."""
    import csv, io
    a, b = rng(month) if month else ("0000", "9999")
    rows = q("SELECT txn_date,type,amount,merchant,category,method,note FROM transactions WHERE user_id=? AND status='confirmed' AND txn_date>=? AND txn_date<? ORDER BY txn_date",
             (uid, a, b))
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["Date", "Time", "Type", "Amount (Rs)", "Paid to / from", "Category", "Method", "Note"])
    for r in rows:
        d = str(r["txn_date"] or "")
        w.writerow([d[:10], d[11:16], "Money in" if r["type"] == "credit" else "Money out", r["amount"], r["merchant"] or "", r["category"] or "", r["method"] or "", r.get("note") or ""])
    return "\ufeff" + buf.getvalue(), len(rows)


def person_message(uid, pid, tone=None):
    p = next((x for x in people(uid) if x["id"] == pid), None)
    if not p:
        raise Err(404, "Not found")
    info = _info(uid, p)
    eff = tone if tone in TONES + ("custom",) else (info["tone"] or (me(uid).get("remind_tone") or "").strip() or "pro")
    return {"phone": p.get("phone") or "", "tone": eff, "text": render_msg(uid, p["name"], info, eff), "principal": info["principal"], "interest": info["interest"],
            "total": info["total"], "rate": info["rate"], "rate_value": info["rate_value"], "rate_unit": info["rate_unit"], "every": int(p.get("remind_every") or 0), "hours": int(p.get("remind_hours") or 0), "auto": bool(p.get("auto_remind")), "last_at": p.get("last_reminded_at") or ""}


def reminded_now(uid, pid):
    run("UPDATE people SET last_reminded=?, last_reminded_at=? WHERE id=? AND user_id=?", (today().isoformat(), dt.datetime.now().isoformat(timespec="seconds"), pid, uid))
    return {"ok": True}


def ledger(uid, pid):
    return q("SELECT * FROM ledger WHERE person_id=? AND user_id=? ORDER BY date DESC, id DESC", (pid, uid))


def add_months(d, k):
    n = d.year * 12 + d.month - 1 + k
    y, m = n // 12, n % 12 + 1
    return dt.date(y, m, min(d.day, calendar.monthrange(y, m)[1]))


def next_emi(rows):
    """Monthly plan for one person: how much, and when the next payment is due. Payments they have made count towards the plan, oldest first."""
    plans = [r for r in rows if r["kind"] == "lent" and (r.get("emi") or 0) > 0 and r.get("emi_first")]
    if not plans:
        return 0, None
    emi = sum(r["emi"] for r in plans)
    first = min(dt.date.fromisoformat(r["emi_first"][:10]) for r in plans)
    paid = sum(r["amount"] for r in rows if r["kind"] == "received")
    return emi, add_months(first, int(paid // emi)).isoformat()


def add_ledger(uid, e):
    kind, amt = e.get("kind"), float(e.get("amount") or 0)
    date = e.get("date") or today().isoformat()
    valid_date(date, allow_future=False)
    if kind not in KINDS or amt <= 0:
        raise Err(422, "Check the amount")
    due = e.get("due") or None
    if due:
        valid_date(due)
    rate = max(float(e.get("rate") or 0), 0) if kind == "lent" else 0
    unit = "year" if e.get("rate_unit") == "year" else "month"
    emi = max(float(e.get("emi") or 0), 0) if kind == "lent" else 0
    emi_first = None
    if emi:
        if not e.get("emi_first"):
            raise Err(422, "Enter the date of the first monthly payment")
        emi_first = valid_date(e["emi_first"]).isoformat()
        due = None
    pid = person_id(uid, e.get("person"))
    phone = norm_phone(e.get("phone"))
    if phone and PHONE_RX.match(phone):                       # a number typed here or picked from the contacts replaces the old one, so reminders go to the right place
        run("UPDATE people SET phone=? WHERE id=? AND user_id=?", (phone, pid, uid))
    elif phone:
        raise Err(422, "Enter a valid phone number, 10 to 13 digits")
    if kind == "lent" and e.get("auto"):
        every = int(e.get("every") if e.get("every") is not None else 7)
        set_contact(uid, pid, {"phone": phone or (q("SELECT phone FROM people WHERE id=? AND user_id=?", (pid, uid), True) or {}).get("phone"),
                               "auto": True, "every": every if every in EVERY_OK else 7, "hours": e.get("hours") or 0, "tone": e.get("tone") or ""})
    return {"pid": pid, "id": ins("INSERT INTO ledger(user_id,person_id,kind,amount,date,note,rate,rate_unit,due,emi,emi_first) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                      (uid, pid, kind, amt, date, str(e.get("note") or "")[:100], rate, unit, due, emi, emi_first))}


def del_ledger(uid, lid):
    run("DELETE FROM ledger WHERE id=? AND user_id=?", (lid, uid))
    return {"ok": True}


def split_txn(uid, tid, b):
    t = q("SELECT * FROM transactions WHERE id=? AND user_id=?", (tid, uid), True)
    names, seen = [], set()
    for n in b.get("people") or []:
        n = re.sub(r"\s+", " ", str(n)).strip()
        if n and n.lower() not in seen:
            seen.add(n.lower())
            names.append(n)
    if not t or not names or t["share"] is not None or t["type"] != "debit":
        raise Err(422, "This cannot be split")
    n = len(names) + (1 if b.get("include_me", True) else 0)
    each = round(t["amount"] / n, 2)
    for nm in names:
        ins("INSERT INTO ledger(user_id,person_id,kind,amount,date,note,txn_id) VALUES(?,?,?,?,?,?,?)",
            (uid, person_id(uid, nm), "split", each, t["txn_date"][:10], t["merchant"] or t["category"], tid))
    run("UPDATE transactions SET share=? WHERE id=?", (round(t["amount"] - each * len(names), 2), tid))
    return {"each": each}


# ---------- investments / budgets / recurring ----------
def investments(uid):
    return q("SELECT * FROM investments WHERE user_id=? ORDER BY invested DESC", (uid,))


def save_inv(uid, i):
    inv, cur, name = float(i.get("invested") or 0), float(i.get("current") or 0), str(i.get("name") or "").strip()[:60]
    if inv < 0 or cur < 0 or not name:
        raise Err(422, "Check the details")
    kind = i.get("kind") or "stocks"
    if i.get("id"):
        run("UPDATE investments SET name=?,kind=?,invested=?,current=?,date=? WHERE id=? AND user_id=?", (name, kind, inv, cur, i.get("date"), i["id"], uid))
        return {"id": i["id"]}
    return {"id": ins("INSERT INTO investments(user_id,name,kind,invested,current,date) VALUES(?,?,?,?,?,?)", (uid, name, kind, inv, cur, i.get("date") or today().isoformat()))}


def del_inv(uid, iid):
    run("DELETE FROM investments WHERE id=? AND user_id=?", (iid, uid))
    return {"ok": True}


def budgets(uid, m):
    a, b = rng(m)
    sp = {r["category"]: r["t"] for r in q(f"SELECT category, SUM({SHARE}) t FROM transactions WHERE user_id=? AND type='debit' AND status='confirmed' AND txn_date>=? AND txn_date<? GROUP BY category", (uid, a, b))}
    lim = {r["category"]: r["monthly_limit"] for r in q("SELECT category,monthly_limit FROM budgets WHERE user_id=?", (uid,))}
    return [{"category": c, "limit": lim.get(c), "spent": sp.get(c, 0)} for c in CATEGORIES if c != SEND_CAT]


def set_budget(uid, b):
    if b.get("category") not in CATEGORIES:
        raise Err(422, "Unknown category")
    lim = float(b.get("monthly_limit") or 0)
    if lim <= 0:
        run("DELETE FROM budgets WHERE user_id=? AND category=?", (uid, b["category"]))
    else:
        _upsert("budgets", ("user_id", "category"), "monthly_limit", (uid, b["category"], lim))
    return {"ok": True}


def post_recurring(uid):
    t, m = today(), now_m()
    a, b = rng(m)
    for r in q("SELECT * FROM recurring WHERE user_id=? AND active=1", (uid,)):
        day = min(r["day_of_month"], calendar.monthrange(t.year, t.month)[1])
        if day > t.day or q("SELECT 1 FROM transactions WHERE user_id=? AND source='recurring' AND merchant=? AND txn_date>=? AND txn_date<?", (uid, r["name"], a, b)):
            continue
        ins("INSERT INTO transactions(user_id,amount,merchant,category,method,card_id,txn_date,source) VALUES(?,?,?,?,?,?,?,'recurring')",
            (uid, r["amount"], r["name"], r["category"], r["method"], r["card_id"], f"{m}-{day:02d}T09:00"))


def recurring(uid):
    return q("SELECT * FROM recurring WHERE user_id=? AND active=1 ORDER BY day_of_month", (uid,))


def add_recurring(uid, r):
    name, amt = str(r.get("name") or "").strip()[:40], float(r.get("amount") or 0)
    if r.get("date"):                              # typed date: we only need the day of the month
        day = valid_date(r["date"]).day
    else:
        day = int(r.get("day_of_month") or 0)
    if not name or amt <= 0 or not 1 <= day <= 31:
        raise Err(422, "Check the details")
    cat = r.get("category") if r.get("category") in CATEGORIES else categorize(name, rules(uid))
    rid = ins("INSERT INTO recurring(user_id,name,amount,category,method,day_of_month,kind) VALUES(?,?,?,?,?,?,?)",
              (uid, name, amt, cat, r.get("method") if r.get("method") in ("upi", "cash") else "upi", day, r.get("kind") or "subscription"))
    post_recurring(uid)
    return {"id": rid}


def del_recurring(uid, rid):
    run("UPDATE recurring SET active=0 WHERE id=? AND user_id=?", (rid, uid))
    return {"ok": True}


# ---------- reminders ----------
def reminders(uid):
    return q("SELECT * FROM reminders WHERE user_id=? AND done=0 ORDER BY remind_on", (uid,))


def add_reminder(uid, r):
    title, on = str(r.get("title") or "").strip()[:80], r.get("remind_on")
    if not title:
        raise Err(422, "What should we remind you about?")
    d = valid_date(on)
    if d < today():
        raise Err(422, "Pick today or a future date")
    return {"id": ins("INSERT INTO reminders(user_id,title,remind_on,amount) VALUES(?,?,?,?)", (uid, title, d.isoformat(), float(r.get("amount") or 0)))}


def done_reminder(uid, rid):
    run("UPDATE reminders SET done=1 WHERE id=? AND user_id=?", (rid, uid))
    return {"ok": True}


def alerts(uid, horizon=7):
    """Everything coming up soon: card bills, money people owe you, your own reminders."""
    out, t = [], today()
    for c in cards(uid):
        if c["kind"] == "credit" and c["outstanding"] > 0 and c["days_left"] is not None and c["days_left"] <= horizon:
            out.append({"kind": "card", "ref": c["id"], "title": f"{c['name']} bill", "amount": c["outstanding"], "date": c["due_date"], "days": c["days_left"]})
    for p in people(uid):
        if p["balance"] <= 0.5:
            continue
        opts = []
        if p["emi_next"]:
            opts.append((p["emi_next"], f"{p['name']}: monthly payment", min(p["emi"], p["balance"])))
        if p["due"]:
            opts.append((p["due"], f"{p['name']} to pay you back", p["balance"]))
        if opts:
            when, title, amt = min(opts)
            days = (dt.date.fromisoformat(when) - t).days
            if days <= horizon:
                out.append({"kind": "lend", "ref": p["id"], "title": title, "amount": amt, "date": when, "days": days})
    for r in reminders(uid):
        days = (dt.date.fromisoformat(r["remind_on"]) - t).days
        if days <= horizon:
            out.append({"kind": "custom", "ref": r["id"], "title": r["title"], "amount": r["amount"], "date": r["remind_on"], "days": days})
    return sorted(out, key=lambda a: a["days"])


def cron_reminders():
    """Called once a day (Vercel Cron). Emails each user about things due today, tomorrow or in their chosen number of days."""
    sent = 0
    for u in q("SELECT * FROM users WHERE email_remind=1 AND email IS NOT NULL"):
        mark = {0, 1, u["remind_days"]}
        for a in alerts(u["id"], 14):
            key = f"{a['kind']}{a['ref']}"
            if (a["days"] in mark or a["days"] < 0 and a["days"] % 3 == 0) and not q("SELECT 1 FROM notif_log WHERE user_id=? AND k=? AND day=?", (u["id"], key, today().isoformat())):
                when = "today" if a["days"] == 0 else "tomorrow" if a["days"] == 1 else f"in {a['days']} days" if a["days"] > 1 else f"{-a['days']} days ago"
                amt = f" ({inr(a['amount'])})" if a["amount"] else ""
                if send_mail(u["email"], f"Finora reminder: {a['title']}", f"Hi {u['name']},\n\n{a['title']}{amt} is due {when} ({a['date']}).\n\nOpen Finora to take care of it.\n"):
                    run("INSERT INTO notif_log(user_id,k,day) VALUES(?,?,?)", (u["id"], key, today().isoformat()))
                    sent += 1
    return {"sent": sent}


# ---------- summary + smart insights ----------
def _insights(uid, m, total, cats, prevcats):
    out, t = [], today()
    add = lambda lvl, text: out.append({"level": lvl, "text": text})
    for c in cats:
        p = prevcats.get(c["name"], 0)
        if p > 0 and c["amt"] > p * 1.3 and c["amt"] - p > 500:
            add("warn", f"{c['name']} is up {round((c['amt'] / p - 1) * 100)}% vs last month ({inr(c['amt'])} vs {inr(p)})")
    for b in budgets(uid, m):
        if b["limit"] and b["spent"] >= b["limit"] * 0.8:
            add("warn", f"{b['category']} limit {'crossed' if b['spent'] >= b['limit'] else 'is 80% used'}: {inr(b['spent'])} / {inr(b['limit'])}")
    a, e = rng(m)
    unusual = 0
    for tx in q(f"SELECT * FROM transactions WHERE user_id=? AND type='debit' AND status='confirmed' AND txn_date>=? AND txn_date<? ORDER BY {SHARE} DESC LIMIT 20", (uid, a, e)):
        hist = [r["amount"] for r in q("SELECT amount FROM transactions WHERE user_id=? AND type='debit' AND status='confirmed' AND category=? AND id!=?", (uid, tx["category"], tx["id"]))]
        if len(hist) >= 5 and unusual < 2 and tx["amount"] > statistics.mean(hist) + 2 * statistics.pstdev(hist):
            unusual += 1
            add("warn", f"Unusual: {inr(tx['amount'])} at {tx['merchant'] or tx['category']} is far above your normal {tx['category']} spend")
    for al in alerts(uid, 5):
        if al["kind"] == "card":
            add("warn", f"{al['title']} {inr(al['amount'])} is due in {al['days']} days")
    n_oth = q("SELECT COUNT(*) n FROM transactions WHERE user_id=? AND type='debit' AND status='confirmed' AND category='Others' AND txn_date>=? AND txn_date<?", (uid, a, e), True)["n"]
    if n_oth >= 3:
        add("info", f"{n_oth} payments are in 'Others'. Tap Others in the chart to sort them.")
    if m == now_m() and total and t.day >= 3:
        add("info", f"At this pace you will spend about {inr(total / t.day * calendar.monthrange(t.year, t.month)[1])} by month end")
    return out


def summary(uid, month=None):
    u = me(uid)
    m = month or now_m()
    check_month(u, m)
    a, b = rng(m)
    pa, pb = rng(shift(m, -1))
    base = "FROM transactions WHERE user_id=? AND type='debit' AND status='confirmed' AND txn_date>=? AND txn_date<?"
    tot = lambda x, y: q(f"SELECT COALESCE(SUM({SHARE}),0) t {base}", (uid, x, y), True)["t"]
    total, last = tot(a, b), tot(pa, pb)
    income = q("SELECT COALESCE(SUM(amount),0) t FROM transactions WHERE user_id=? AND type='credit' AND status='confirmed' AND txn_date>=? AND txn_date<?", (uid, a, b), True)["t"]
    prevcats = {r["name"]: r["amt"] for r in q(f"SELECT category name, SUM({SHARE}) amt {base} GROUP BY category", (uid, pa, pb))}
    cats = q(f"SELECT category name, SUM({SHARE}) amt, COUNT(*) n, MAX({SHARE}) mx {base} GROUP BY category ORDER BY amt DESC", (uid, a, b))
    for c in cats:
        c["prev"] = prevcats.get(c["name"], 0)
    t = today()
    forecast = total / t.day * calendar.monthrange(t.year, t.month)[1] if m == now_m() and total and t.day >= 3 else None
    daily = {int(r["d"]): r for r in q(f"SELECT substr(txn_date,9,2) d, SUM({SHARE}) amt, COUNT(*) n {base} GROUP BY substr(txn_date,9,2)", (uid, a, b))}
    ndays = calendar.monthrange(int(m[:4]), int(m[5:]))[1]
    months = []
    for k in (-2, -1, 0):                                       # the 3 months a free account can see
        mm = shift(now_m(), k)
        months.append({"month": mm, "amt": tot(*rng(mm)) if mm >= oldest_month(u) else None})
    payees = q(f"SELECT MAX(merchant) name, SUM({SHARE}) amt, COUNT(*) n, MAX({SHARE}) mx, MAX(is_send) is_send {base} AND merchant!='' GROUP BY LOWER(merchant) ORDER BY amt DESC LIMIT 15", (uid, a, b))
    return {"month": m, "total": total, "last": last, "income": income, "forecast": forecast, "goal": float(u["goal"] or 0), "categories": cats,
            "methods": q(f"SELECT method name, SUM({SHARE}) amt, COUNT(*) n, MAX({SHARE}) mx {base} GROUP BY method ORDER BY amt DESC", (uid, a, b)),
            "payees": payees, "merchants": payees[:5], "daily": [{"d": d, "amt": daily[d]["amt"] if d in daily else 0, "n": daily[d]["n"] if d in daily else 0} for d in range(1, ndays + 1)], "months": months,
            "cards": q("SELECT c.id,c.name,c.kind,c.last4, COALESCE(SUM(t.amount),0) amt FROM cards c LEFT JOIN transactions t ON t.card_id=c.id AND t.type='debit' AND t.status='confirmed' AND t.txn_date>=? AND t.txn_date<? WHERE c.user_id=? GROUP BY c.id,c.name,c.kind,c.last4", (a, b, uid)),
            "insights": _insights(uid, m, total, cats, prevcats)}


def report_data(uid, month):
    u = me(uid)
    m = month or now_m()
    check_month(u, m)
    a, b = rng(m)
    top = q(f"SELECT * FROM transactions WHERE user_id=? AND type='debit' AND status='confirmed' AND txn_date>=? AND txn_date<? ORDER BY {SHARE} DESC LIMIT 15", (uid, a, b))
    rows = q("SELECT t.txn_date,t.type,t.amount,t.share,t.merchant,t.category,t.method,c.last4 FROM transactions t LEFT JOIN cards c ON c.id=t.card_id "
             "WHERE t.user_id=? AND t.status='confirmed' AND t.txn_date>=? AND t.txn_date<? ORDER BY t.txn_date, t.id LIMIT 3000", (uid, a, b))
    return u, m, summary(uid, m), top, {"people": people(uid), "invest": investments(uid), "cards": cards(uid), "rows": rows}
