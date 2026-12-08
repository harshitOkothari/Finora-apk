import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "android", "app", "src", "main", "python"))
from sms_parser import categorize, parse_sms

CASES = [
    ("Rs 450.00 debited from a/c XX1234 to swiggy@upi on 13-11-26. UPI Ref 123456789.", 450, "debit", "Swiggy", "Food & Dining", "upi", "1234"),
    ("Sent Rs.250.00 from HDFC Bank A/C *1234 To RAMESH KUMAR On 12/11/26 Ref 4321 Not You? Call 18002586161", 250, "debit", "Ramesh Kumar", "Others", "upi", "1234"),
    ("Spent Rs.1,299 on HDFC Bank Credit Card XX5566 at AMAZON PAY INDIA on 12-NOV-26. Avl Limit: Rs.45,000", 1299, "debit", "Amazon Pay", "Shopping", "credit", "5566"),
    ("INR 2,000.00 spent on ICICI Bank Card XX9988 on 12-Nov-26 at Uber India. Avl Lmt INR 70,000.", 2000, "debit", "Uber", "Travel", "debit", "9988"),
    ("Dear Customer, Rs 5000.00 credited to A/c XX4321 on 12-11-26 by UPI from ankit@ybl. Avl Bal Rs 10000", 5000, "credit", "Ankit", "Others", "upi", "4321"),
    ("Rs.500 withdrawn from A/c XX1111 at ATM on 12-11-26. Avl bal Rs 3000", 500, "debit", "ATM withdrawal", "Others", "debit", "1111"),
]
for sms, amt, typ, mer, cat, meth, l4 in CASES:
    p = parse_sms(sms)
    got = (p["amount"], p["type"], p["merchant"], p["category"], p["method"], p["last4"])
    exp = (amt, typ, mer, cat, meth, l4)
    print("OK  " if got == exp else "FAIL", got, "" if got == exp else f"expected {exp}")
assert parse_sms("hello there") is None
for t, c in [("food", "Food & Dining"), ("Lunch with team", "Food & Dining"), ("cola", "Others"), ("ola ride", "Travel"), ("movie night", "Entertainment"),
             ("rent", "Bills & EMI"), ("medicine", "Health"), ("tuition fees", "Education"), ("xyz", "Others")]:
    r = categorize(t)
    print("OK  " if r == c else "FAIL", t, "->", r)
print("person hint:", parse_sms(CASES[1][0])["person_hint"], parse_sms(CASES[0][0])["person_hint"])

# real-world bank message formats (amount, type, shop contained in merchant)
for txt, amt, typ, shop in [
    ("Dear UPI user A/C X1234 debited by 249.0 on date 13Nov26 trf to SWIGGY Refno 331234567890 If not u? call 1800111109-SBI", 249, "debit", "swiggy"),
    ("Sent Rs.150.00 From HDFC Bank A/C *1234 To RAMU On 13/11/26 Ref 331234567890 Not You? Call 18002586161", 150, "debit", "ramu"),
    ("INR 2,450.00 spent on ICICI Bank Card XX9876 on 13-Nov-26 at AMAZON PAY. Avl Limit INR 97,550.00", 2450, "debit", "amazon"),
    ("Rs. 5,000.00 credited to your A/c XX1234 on 13-11-26 by SALARY ACME CORP. Avl Bal Rs 20,000", 5000, "credit", ""),
    ("Rs 500 withdrawn at ATM from A/c XX1234 on 13-11-26. Avl bal Rs 9,500", 500, "debit", "atm"),
    ("Paid Rs.60 to Chai Point via Paytm UPI. Ref 331234567890", 60, "debit", "chai")]:
    r = parse_sms(txt, [])
    good = r and r["amount"] == amt and r["type"] == typ and shop in r["merchant"].lower()
    print(("OK   " if good else "FAIL ") + f"bank SMS {amt} {typ} {shop!r} -> {r and (r['amount'], r['merchant'])}")
    assert good
print("ALL GOOD")
