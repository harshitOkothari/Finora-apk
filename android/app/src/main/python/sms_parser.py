import re

CATEGORIES = ["Food & Dining", "Shopping", "Travel", "Utilities", "Bills & EMI",
              "Health", "Entertainment", "Education", "Friends & Family", "Others"]
SEND_CAT = "Friends & Family"

KEYWORDS = {
    "Food & Dining": "food foods eat eating lunch dinner breakfast brunch snack snacks tea coffee chai biryani thali maggi momos paratha pizza burger "
                     "juice shake icecream sweets mithai restaurant cafe canteen mess tiffin dhaba bakery zomato swiggy domino dominos mcdonald mcdonalds "
                     "kfc subway starbucks chaayos haldiram blinkit zepto bigbasket instamart dunzo grocery groceries kirana vegetable vegetables sabzi "
                     "fruit fruits milk dairy",
    "Shopping": "shopping clothes clothing shirt jeans shoes sandals gift amazon flipkart myntra ajio meesho nykaa reliance dmart mall croma "
                "decathlon lenskart zudio westside ikea electronics accessories",
    "Travel": "travel cab taxi auto rickshaw bus train metro flight ticket tickets petrol diesel fuel parking toll fastag uber ola rapido irctc "
              "redbus makemytrip goibibo ixigo cleartrip indigo akasa yulu hotel trip",
    "Utilities": "electricity current recharge wifi broadband internet fibernet gas cylinder water dth jio airtel vodafone vi bsnl jvvnl tata",
    "Bills & EMI": "emi loan insurance lic rent premium installment subscription bill",
    "Health": "medicine medicines medical doctor hospital clinic pharmacy pharmeasy netmeds apollo medplus 1mg diagnostic dental dentist gym cult "
              "lab checkup",
    "Entertainment": "movie movies film cinema netflix spotify hotstar prime youtube bookmyshow pvr inox zee5 sonyliv jiocinema steam game games "
                     "gaming party concert club ott",
    "Education": "fees fee tuition course courses book books exam college school jecrc udemy coursera unacademy byju physics wallah vedantu stationery "
                 "xerox printout notes",
}
_RX = {c: re.compile(r"\b(?:" + "|".join(re.escape(w) for w in sorted(set(v.split()), key=len, reverse=True)) + r")(?:s|es)?\b", re.I)
       for c, v in KEYWORDS.items()}

# "Rs 249", "INR 249", "₹249" and also SBI-style "debited by 249.0" (no currency word)
_AMT = re.compile(r"(?:(?:rs\.?|inr|₹)\s?|(?:debited|credited|withdrawn|spent|paid|sent|received|transferred)\s+(?:by|for|of)\s+)([\d,]+(?:\.\d{1,2})?)", re.I)
_DEBIT = re.compile(r"debited|spent|paid|sent|withdrawn|purchase|payment of|transferred", re.I)
_CREDIT = re.compile(r"credited|received|refund|cashback|deposited", re.I)
_LAST4 = re.compile(r"(?:a/c|acct|account|card|xx|ending|x)\D{0,6}(\d{4})\b", re.I)
_MERCH = [
    re.compile(r"\b(?:UPI|IMPS|NEFT)[/\-]\d+[/\-]([A-Za-z][A-Za-z0-9 .&_@]{1,30}?)(?:[/\-]|\s{2,}|$)", re.I),
    re.compile(r"\b(?:info:?|vpa)\s+(?:UPI[-/])?([A-Za-z][A-Za-z0-9 .&_@-]{2,30}?)(?=\s+(?:on|ref|refno|via|upi|using|avl|bal|txn)\b|[.,;(]|$)", re.I),
    re.compile(r"\b(?:to|at|from)\s+(?:VPA\s+)?([A-Za-z0-9][A-Za-z0-9 .&_@-]{2,30}?)(?=\s+(?:on|ref|refno|via|upi|using|avl|bal|txn|for)\b|[.,;(]|$)", re.I),
]
_BAD = re.compile(r"^(a/c|acct|account|your|the|card|xx|bank|you)\b", re.I)
_NOISE = re.compile(r"\b(ltd|pvt|private|limited|india|ref|upi)\b\.?", re.I)


def categorize(text, rules=None):
    t = (text or "").lower()
    for kw, cat in (rules or {}).items():          # what the user taught us wins
        if kw and kw in t:
            return cat
    for cat, rx in _RX.items():
        if rx.search(t):
            return cat
    return "Others"


def tidy_name(raw):
    s = (raw or "").split("@")[0].strip()
    if re.fullmatch(r"[\d\s+-]{6,}", s):            # a bare phone number tells us nothing
        return ""
    s = _NOISE.sub("", re.sub(r"[._]+", " ", s)).strip(" -/")
    s = re.sub(r"\s+", " ", s)
    return s.title() if s and (s.islower() or s.isupper()) else s


_BIZ = re.compile(r"\b(store|stores|mart|shop|pvt|ltd|llp|services?|enterprises?|traders?|trading|hotel|restaurant|cafe|bakery|medical|pharmacy|general|centre|center|clinic|hospital|school|college|bank|petrol|pump|recharge|salon|parlou?r|gym|mess|bill|rent|emi|fees?|insurance|agency|corp|company|india|online|app|pay|wallet|mobile|electric\w*|tech\w*)\b", re.I)


def looks_person(name, category="Others"):
    """Soft guess: 1-3 plain words, letters only, not a known shop or business-sounding name."""
    words = (name or "").split()
    return (category == "Others" and 1 <= len(words) <= 3 and all(w.isalpha() and len(w) >= 2 for w in words) and len(name) >= 3 and not _BIZ.search(name))


def parse_sms(text, rules=None):
    """dict, or None if the text has no amount."""
    text = text or ""
    m = None
    for x in _AMT.finditer(text):
        if not re.search(r"(avl|bal|balance|available|limit)\W*(?:\w+\W+){0,2}$", text[max(0, x.start() - 25):x.start()], re.I):
            m = x
            break
    if not m:
        return None
    credit = bool(_CREDIT.search(text)) and not _DEBIT.search(text)
    low = text.lower()
    atm = "atm" in low or "withdrawn" in low
    method = "credit" if "credit card" in low else "debit" if ("debit card" in low or atm) else "upi" if "upi" in low or "vpa" in low else "debit" if "card" in low else "upi"
    merchant = ""
    for rx in _MERCH:
        mm = rx.search(text)
        if mm and not _BAD.match(mm.group(1).strip()):
            merchant = tidy_name(mm.group(1))
            if merchant:
                break
    if atm:
        merchant = "ATM withdrawal"
    l4 = _LAST4.search(text)
    cat = categorize(f"{merchant} {text}" if merchant else text, rules)
    if cat != "Others" and merchant == "":
        cat = categorize(text, rules)
    return {"amount": float(m.group(1).replace(",", "")), "type": "credit" if credit else "debit", "merchant": merchant,
            "method": method, "last4": l4.group(1) if l4 else None, "category": cat,
            "person_hint": method == "upi" and not credit and looks_person(merchant, cat)}
