"""Finora on the phone. The screens ask for things like GET /api/summary; the app hands each request to handle(), which answers it from
the database on this phone. There is no server and no internet. All the real logic is in core.py."""
import base64
import json
import re
import traceback
import urllib.parse
from pathlib import Path

import core
import db

from core import Err

_UID = None
_FONTS = ""
LOCAL_EMAIL = "on-this-phone"


def init(data_dir, fonts_dir=""):
    """Called once when the app starts. data_dir is the app's private storage; nothing here can be read by other apps."""
    global _UID
    db.set_path(Path(data_dir) / "finora.db")
    global _FONTS
    _FONTS = fonts_dir or ""
    _UID = None
    uid = _user()
    core.purge_old(uid)
    return "ok"


def _user():
    """There is exactly one person on a phone, so there is one account. It is created on first use."""
    global _UID
    if _UID:
        return _UID
    row = db.q("SELECT id FROM users ORDER BY id LIMIT 1", (), True)
    if row:
        _UID = row["id"]
    else:
        _UID = core._new_user(LOCAL_EMAIL, "")
        db.run("UPDATE users SET plan='pro', email_remind=0 WHERE id=?", (_UID,))
    return _UID


def daily():
    """Run once a day by the app: removes payments older than 3 months and returns what is due soon (JSON list)."""
    uid = _user()
    core.purge_old(uid)
    core.post_recurring(uid)
    return json.dumps(core.alerts(uid))


def sms(text, auto=False):
    """A bank message arrived. Parse it and save it: straight away (auto) or as 'waiting for your OK'. Returns the entry (JSON)."""
    uid = _user()
    return json.dumps(core.ingest_sms(uid, str(text or ""), bool(auto)), default=str)


def sms_ok(text):
    """True when the text looks like a payment message we can read (used before showing a notification)."""
    try:
        from sms_parser import parse_sms
        return bool(parse_sms(text or "", core.rules(_user())))
    except Exception:
        return False


# ---------- routes ----------
ROUTES = []


def route(method, pattern):
    rx = re.compile("^" + re.sub(r"\{(\w+)\}", r"(?P<\1>[^/]+)", pattern) + "$")

    def deco(fn):
        ROUTES.append((method, rx, fn))
        return fn
    return deco


def _int(v, d=None):
    try:
        return int(v)
    except (TypeError, ValueError):
        return d


@route("GET", "/health")
def _health(u, a, b, p):
    return {"ok": True, "db": "phone"}


@route("GET", "/config")
def _config(u, a, b, p):
    return {"local": True, "google_client_id": "", "owner_email": core.OWNER_EMAIL, "email_ready": False, "free_months": core.FREE_MONTHS}


@route("POST", "/setup")
def _setup(u, a, b, p):
    """First run: save the name. Returns the same shape the old sign-up did."""
    name = str(b.get("name") or "").strip()[:40]
    if len(name) < 1:
        raise Err(422, "Please type your name")
    core.update_settings(u, {"name": name})
    return {"user": core.public_user(core.me(u)), "new": True}


# quick card (opened from a notification, the tile or the long-press menu)
@route("GET", "/q/info")
def _qinfo(u, a, b, p):
    pend = core.pending(u)
    return {"name": core.me(u)["name"], "cards": core.cards(u), "payees": core.recent_payees(u), "pending": pend[-1] if pend else None}


@route("GET", "/q/parse")
def _qparse(u, a, b, p):
    return core.parse_for(u, a.get("text", ""))


@route("GET", "/q/suggest")
def _qsuggest(u, a, b, p):
    return core.suggest(u, a.get("text", ""))


@route("POST", "/q/save")
def _qsave(u, a, b, p):
    return core.confirm_txn(u, b["id"], b) if b.get("id") else core.add_txn(u, b)


@route("POST", "/q/discard")
def _qdiscard(u, a, b, p):
    return core.del_txn(u, b.get("id"))


@route("POST", "/sms")
def _sms(u, a, b, p):
    return core.ingest_sms(u, str(b.get("text") or ""), bool(b.get("auto")))


@route("POST", "/people/{pid}/contact")
def _contact(u, a, b, p):
    return core.set_contact(u, int(p["pid"]), b)


@route("GET", "/reminders/people")
def _people_due(u, a, b, p):
    return core.people_due(u, _int(a.get("days"), 3), a.get("all") != "1")


@route("POST", "/reminders/people/sent")
def _people_sent(u, a, b, p):
    return core.mark_sent(u, b.get("keys"))


@route("GET", "/people/{pid}/message")
def _person_msg(u, a, b, p):
    """The ready-to-send message for one person, plus what they owe right now."""
    return core.person_message(u, int(p["pid"]), a.get("tone"))


@route("POST", "/people/{pid}/interest")
def _person_interest(u, a, b, p):
    return core.set_interest(u, int(p["pid"]), b.get("rate"), b.get("unit"))


@route("POST", "/people/{pid}/sent")
def _person_sent(u, a, b, p):
    return core.reminded_now(u, int(p["pid"]))


@route("GET", "/me")
def _me(u, a, b, p):
    return core.public_user(core.me(u))


@route("POST", "/settings")
def _settings(u, a, b, p):
    return core.update_settings(u, b)


@route("POST", "/data/clear")
def _clear(u, a, b, p):
    return core.clear_data(u, b)


@route("GET", "/export")
def _export(u, a, b, p):
    data = json.dumps(core.export_data(u), indent=2, default=str).encode()
    return {"__file__": True, "name": "finora-backup.json", "mime": "application/json", "b64": base64.b64encode(data).decode()}


@route("GET", "/summary")
def _summary(u, a, b, p):
    return core.summary(u, a.get("month"))


@route("GET", "/transactions")
def _txns(u, a, b, p):
    return core.list_txns(u, a.get("month"), _int(a.get("card_id")), a.get("category"), a.get("payee"), _int(a.get("limit"), 50), a.get("method"))


@route("POST", "/transactions")
def _add_txn(u, a, b, p):
    return core.add_txn(u, b)


@route("POST", "/transactions/{tid}/confirm")
def _confirm(u, a, b, p):
    return core.confirm_txn(u, int(p["tid"]), b)


@route("DELETE", "/transactions/{tid}")
def _del_txn(u, a, b, p):
    return core.del_txn(u, int(p["tid"]))


@route("POST", "/transactions/{tid}/split")
def _split(u, a, b, p):
    return core.split_txn(u, int(p["tid"]), b)


@route("GET", "/pending")
def _pending(u, a, b, p):
    return core.pending(u)


@route("GET", "/suggest")
def _suggest(u, a, b, p):
    return core.suggest(u, a.get("text", ""))


@route("GET", "/payees")
def _payees(u, a, b, p):
    return core.recent_payees(u)


@route("POST", "/parse")
def _parse(u, a, b, p):
    return core.parse_for(u, str(b.get("text") or ""))


@route("GET", "/cards")
def _cards(u, a, b, p):
    return core.cards(u)


@route("POST", "/cards")
def _add_card(u, a, b, p):
    return core.save_card(u, b)


@route("POST", "/cards/{cid}")
def _edit_card(u, a, b, p):
    return core.save_card(u, b, int(p["cid"]))


@route("DELETE", "/cards/{cid}")
def _del_card(u, a, b, p):
    return core.del_card(u, int(p["cid"]))


@route("GET", "/cards/{cid}/payments")
def _card_pays(u, a, b, p):
    return core.card_payments(u, int(p["cid"]))


@route("POST", "/cards/{cid}/payments")
def _card_pay(u, a, b, p):
    return core.pay_card(u, int(p["cid"]), b)


@route("GET", "/people")
def _people(u, a, b, p):
    return core.people(u)


@route("GET", "/people/{pid}/ledger")
def _ledger(u, a, b, p):
    return core.ledger(u, int(p["pid"]))


@route("POST", "/ledger")
def _add_ledger(u, a, b, p):
    return core.add_ledger(u, b)


@route("DELETE", "/ledger/{lid}")
def _del_ledger(u, a, b, p):
    return core.del_ledger(u, int(p["lid"]))


@route("GET", "/investments")
def _inv(u, a, b, p):
    return core.investments(u)


@route("POST", "/investments")
def _save_inv(u, a, b, p):
    return core.save_inv(u, b)


@route("DELETE", "/investments/{iid}")
def _del_inv(u, a, b, p):
    return core.del_inv(u, int(p["iid"]))


@route("GET", "/budgets")
def _budgets(u, a, b, p):
    return core.budgets(u, a.get("month") or core.now_m())


@route("POST", "/budgets")
def _set_budget(u, a, b, p):
    return core.set_budget(u, b)


@route("GET", "/recurring")
def _recurring(u, a, b, p):
    return core.recurring(u)


@route("POST", "/recurring")
def _add_recurring(u, a, b, p):
    return core.add_recurring(u, b)


@route("DELETE", "/recurring/{rid}")
def _del_recurring(u, a, b, p):
    return core.del_recurring(u, int(p["rid"]))


@route("GET", "/reminders")
def _reminders(u, a, b, p):
    return core.reminders(u)


@route("POST", "/reminders")
def _add_reminder(u, a, b, p):
    return core.add_reminder(u, b)


@route("POST", "/reminders/{rid}/done")
def _done_reminder(u, a, b, p):
    return core.done_reminder(u, int(p["rid"]))


@route("GET", "/alerts")
def _alerts(u, a, b, p):
    return core.alerts(u)


@route("GET", "/wrap")
def _wrap(u, a, b, p):
    return core.wrap(u, "month" if a.get("period") == "month" else "week")


@route("GET", "/alerts/smart")
def _smart(u, a, b, p):
    return core.smart_alerts(u, a.get("force") == "1")


@route("GET", "/export/csv")
def _csv(u, a, b, p):
    text, n = core.export_csv(u, a.get("month"))
    name = "finora-" + (a.get("month") or "all") + ".csv"
    return {"__file__": True, "name": name, "mime": "text/csv", "b64": base64.b64encode(text.encode("utf-8")).decode(), "rows": n}


@route("GET", "/report")
def _report(u, a, b, p):
    import report                      # loaded only when a PDF is asked for, so the app starts fast
    if _FONTS:
        report.FONTS = Path(_FONTS)
    usr, m, s, top, extra = core.report_data(u, a.get("month"))
    pdf = report.build_pdf(m, s, top, usr["name"] or "Finora user", extra, usr["pdf_pw"], usr["id"])
    return {"__file__": True, "name": report.pdf_name(m, usr["name"]), "mime": "application/pdf", "b64": base64.b64encode(pdf).decode()}


def handle(method, url, body=""):
    """One request in, one JSON answer out: {"status": 200, "data": ...} or {"status": 4xx, "detail": "..."}."""
    try:
        parts = urllib.parse.urlsplit(url)
        path = parts.path[4:] if parts.path.startswith("/api") else parts.path
        args = {k: v[0] for k, v in urllib.parse.parse_qs(parts.query).items()}
        b = json.loads(body) if body else {}
        if not isinstance(b, dict):
            b = {}
        uid = _user()
        for m, rx, fn in ROUTES:
            if m != method:
                continue
            hit = rx.match(path)
            if hit:
                if not path.startswith(("/health", "/config", "/setup")):
                    core.post_recurring(uid)
                return json.dumps({"status": 200, "data": fn(uid, args, b, hit.groupdict())}, default=str)
        return json.dumps({"status": 404, "detail": "Not found"})
    except Err as e:
        return json.dumps({"status": e.code, "detail": e.msg})
    except Exception:
        traceback.print_exc()
        return json.dumps({"status": 500, "detail": "Something went wrong. Please try again."})
