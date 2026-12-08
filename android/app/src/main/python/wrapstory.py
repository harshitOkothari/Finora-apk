"""Weekly / monthly Wrap: the story-style recap (like Spotify Wrapped) with playful roast lines.
Pure functions: core.wrap() gathers the numbers and calls build() to turn them into slides. Roasts are Hinglish and about spending habits only."""

DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
FULL = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def inr(x):
    return "₹" + (f"{x:,.0f}" if abs(x - round(x)) < 0.005 else f"{x:,.2f}")


def pick(options, seed):
    return options[seed % len(options)]


TOTAL_UP_BIG = ["Pichle hafte se {p}% zyada. Wallet ne resignation letter bhej diya hai.", "{p}% upar! Paisa udaane ki Olympics hai kya? Gold tumhara hai.",
                "Spending {p}% badh gayi. Salary bhi soch rahi hai ki usse kya galti hui."]
TOTAL_UP = ["{p}% zyada kharcha. Sab 'bas ek chhoti si cheez' ka kamaal hai.", "Thoda upar gaye ho ({p}%). Abhi bhi bachne ka time hai, bas tum sunoge nahi."]
TOTAL_SAME = ["Pichle hafte jaisa hi. Consistent ho, galat cheez mein, par consistent.", "Na zyada, na kam. Tumhara kharcha bhi comfort zone mein rehta hai."]
TOTAL_FIRST = ["Pehla wrap hai. Ab tumhari har galti yaad rakhi jayegi.", "Welcome. Aaj se tumhare paise ka CCTV on hai."]
TOTAL_DOWN = ["{p}% kam kharcha. Control dikha rahe ho. Swiggy tumhe miss karega.", "Kharcha {p}% neeche. Ghar ka khana khaane lage ho kya?"]
TOTAL_DOWN_BIG = ["{p}% kam! Kisi ne tumhara UPI PIN badal diya kya?", "Itna kam kharcha? Ya to saint ban gaye ho ya tracker band tha."]

CAT = {
    "Food & Dining": ["Swiggy-Zomato ke sabse bade shareholder tum ho. Dividend kab milega?", "Pet bhara hai par wallet khaali. Classic foodie arc.", "Ghar mein kitchen hai, yaad hai? Upar waale ne diya tha."],
    "Shopping": ["Cart mein daalna free hai, par tumne to checkout bhi kar diya.", "'Sirf dekhne gaya tha.' Haan haan, hum sab ne suna hai.", "Tumhari almari ko ab ek alag pincode chahiye."],
    "Travel": ["Ola-Uber ko is hafte tumne bonus de diya.", "Cab ka kharcha dekh ke lagta hai tumhare paas driver nahi, driver ke paas tum ho.", "Ghoomte raho, paisa to wahi chhod aaoge."],
    "Utilities": ["Bijli, wifi, recharge: adulting ka subscription band nahi hota.", "Utilities sabse upar? Ghar chalana bhi ek full-time job hai."],
    "Bills & EMI": ["EMI tumhari sabse loyal relationship hai: har mahine aati hai, kabhi miss nahi karti.", "Bills ne is hafte tumse zyada mehnat ki."],
    "Health": ["Health pe kharcha: sahi hai. Sirf Swiggy se dosti kam karo.", "Doctor ki fees nikli, matlab junk food ka bill aa gaya."],
    "Entertainment": ["Movie, games, OTT: kamai ka sahi hisaab. Bas 'free trial' cancel karna yaad rakhna.", "Entertainment top pe? Tumhari life ek web series hai, aur tum producer."],
    "Education": ["Padhai pe kharcha? Respect. Ab padh bhi lo.", "Course kharid liya, ab dekhna bhi hai. Bookmark mat banao."],
    "Friends & Family": ["Dosto pe udaana pyaar hai, ya ATM hone ka bahana?"],
    "Others": ["'Others' sabse upar: matlab tumhe bhi nahi pata paisa kahan gaya.", "Category 'Others' ka matlab hai: mystery. Detective ban jao."],
}
PAYEE_MANY = ["{name} ko {n} baar. Wo to tumhe loyalty card dene waale honge.", "{name} aur tumhara relationship status: 'it's complicated'. {n} baar mile is baar."]
PAYEE_SOME = ["{name} tumhara favourite hai. {n} baar milna hua.", "{name} ke yahan {n} baar. Regular customer ka drama chalu hai."]
PAYEE_FEW = ["Top payee ko sirf {n} baar? Tumhara kharcha bikhra hua hai, kisi ke loyal nahi ho."]
BIG_HIGH = ["Ek hi jhatke mein {a} ({m}). Hope it was worth it, ya bas FOMO tha?", "{a} ek baar mein? Tumhara wallet abhi tak chakkar kha raha hai."]
BIG_MID = ["{a} ({m}). Itne mein ghar pe dal-chawal ka poora hafta nikal jata.", "{a} ek payment mein. Rukna chahiye tha, par rukte kab ho."]
BIG_LOW = ["Sabse bada kharcha sirf {a}? Kanjoos nahi, disciplined. Ya darpok.", "Biggest spend {a}. Itna chhota? Tum to financial advisor ban gaye."]
LATE_MANY = ["Raat 11 ke baad {n} payments. Neend se zyada pyaar tumhe cart se hai.", "{n} payments midnight ke baad. Kya raat ko paisa zyada udta hai?"]
LATE_FEW = ["Raat ko {n} payment. Midnight snack ya midnight shopping?"]
LATE_ZERO = ["Raat ko ek bhi payment nahi. Sone waale sant ho tum."]
OWED = ["{who} ke paas tumhara {a} atka hai. Bank mat bano, recovery agent bano.", "{a} bahar ghoom raha hai, aur tum wapas maangne se sharma rahe ho.",
        "{who} ne tumse {a} udhaar liya. Reminder bhejo, dosti baad mein."]
EARN = ["Kamai kharche se zyada. Finally adult ho rahe ho.", "Paisa aaya zyada, gaya kam. Kisi ko pata na chale, nazar lag jati hai."]
NOEARN = ["Aaya kuch nahi, gaya sab kuch. Classic.", "Income ka naam nahi, kharcha ka ant nahi."]
FRIENDS = ["Doston ko {a} bheja. Dost hain ya EMI?", "{a} dosto ko. Tumhare dil mein jitna pyaar, wallet mein utni jagah kam."]


def build(d):
    """d holds the raw numbers. Returns the story: one entry per card with a plain 'fact' line and a 'roast' line."""
    seed = d["seed"]
    t, ch, top = d["total"], d["change"], d["top_cat"]
    p = abs(ch) if ch is not None else 0
    if ch is None:
        tr = pick(TOTAL_FIRST, seed)
    elif ch >= 30:
        tr = pick(TOTAL_UP_BIG, seed)
    elif ch >= 10:
        tr = pick(TOTAL_UP, seed)
    elif ch > -10:
        tr = pick(TOTAL_SAME, seed)
    elif ch > -30:
        tr = pick(TOTAL_DOWN, seed)
    else:
        tr = pick(TOTAL_DOWN_BIG, seed)
    cards = {"total": {"fact": f"{inr(t)} spent over {d['count']} payments, about {inr(d['per_day'])} a day.", "roast": tr.format(p=p)}}
    if top:
        cards["category"] = {"fact": f"{top['name']} took {top['pct']}% of what you spent ({inr(top['amount'])}).", "roast": pick(CAT.get(top["name"], CAT["Others"]), seed)}
    if d["top_payee"]:
        pp = d["top_payee"]
        pool = PAYEE_MANY if pp["count"] >= 5 else PAYEE_SOME if pp["count"] >= 3 else PAYEE_FEW
        cards["payee"] = {"fact": f"{pp['name']}: {pp['count']} payments, {inr(pp['amount'])} in total.", "roast": pick(pool, seed + 1).format(name=pp["name"], n=pp["count"])}
    if d["biggest"]:
        b = d["biggest"]
        pool = BIG_HIGH if b["amount"] >= 5000 else BIG_MID if b["amount"] >= 1000 else BIG_LOW
        cards["biggest"] = {"fact": f"Biggest single payment: {inr(b['amount'])} to {b['merchant'] or 'someone'} on {b['day']}.", "roast": pick(pool, seed + 2).format(a=inr(b["amount"]), m=b["merchant"] or "kisi ko")}
    dz = d["danger_day"]
    if dz:
        if d["weekend_pct"] >= 60:
            dr = f"Weekend pe {d['weekend_pct']}% udaaye. Monday ko poochna paisa kahan gaya."
        elif d["weekend_pct"] <= 15 and t > 0:
            dr = f"Weekend pe sirf {d['weekend_pct']}%. Weekend pe ghar pe so jaate ho kya?"
        else:
            dr = f"{FULL[dz['i']]} ko tumhara wallet khatre mein hota hai. {FULL[dz['i']]} ko phone ghar pe chhod do."
        cards["days"] = {"fact": f"{FULL[dz['i']]} was your most expensive day ({inr(dz['amount'])}).", "roast": dr}
    n = d["late_night"]
    hr = pick(LATE_MANY, seed + 3).format(n=n) if n >= 3 else pick(LATE_FEW, seed).format(n=n) if n >= 1 else pick(LATE_ZERO, seed)
    if d["no_spend_days"] >= 3:
        hr += f" Plus {d['no_spend_days']} din zero kharcha: discipline ya bas paisa khatam?"
    cards["habits"] = {"fact": f"{n} late-night payments (11 pm to 5 am). {d['no_spend_days']} days with no spending.", "roast": hr}
    if d["people_owe_n"] > 0:
        mr = pick(OWED, seed + 4).format(who="Ek bande" if d["people_owe_n"] == 1 else f"{d['people_owe_n']} logon", a=inr(d["people_owe"]))
    elif d["received"] > t > 0:
        mr = pick(EARN, seed + 4)
    elif d["received"] == 0 and t > 0:
        mr = pick(NOEARN, seed + 4)
    elif d["sent_friends"] > 0:
        mr = pick(FRIENDS, seed + 4).format(a=inr(d["sent_friends"]))
    else:
        mr = pick(EARN, seed + 4)
    cards["money"] = {"fact": f"In: {inr(d['received'])}. Out: {inr(t)}. Sent to friends: {inr(d['sent_friends'])}. Still owed to you: {inr(d['people_owe'])}.", "roast": mr}
    title, desc = personality(d)
    cards["verdict"] = {"title": title, "fact": desc, "roast": desc}
    return cards


def personality(d):
    top = (d["top_cat"] or {}).get("name")
    if d["total"] <= 0:
        return "The Ghost", "Spent nothing. Even your wallet is confused."
    if d["late_night"] >= 3 and top == "Food & Dining":
        return "The Midnight Muncher", "Tumhari bhookh raat ko jaagti hai, aur wallet ko neend nahi aati."
    if d["late_night"] >= 3:
        return "The 2 AM Cart Warrior", "Duniya soti hai, tum checkout karte ho."
    if top == "Food & Dining":
        return "The Foodie Philanthropist", "Tum restaurants ke liye daan-dharm kar rahe ho."
    if top == "Travel":
        return "The Cab Connoisseur", "Tumhara asli ghar to Uber ki back seat hai."
    if top == "Shopping":
        return "The Cart Champion", "Tum sale ke season ke brand ambassador ho."
    if top == "Entertainment":
        return "The Plot Twist", "Paisa gaya, kahani mili. Fair trade hai na?"
    if d["change"] is not None and d["change"] <= -30:
        return "The Silent Saver", "Chup chaap bachaate ho. Dangerous type."
    if d["count"] >= 25:
        return "The UPI Warrior", "Tumhari ungli ka stamina dekh ke bank bhi darta hai."
    if d["weekend_pct"] >= 60:
        return "The Weekend Warrior", "Hafte bhar saint, Saturday ko CEO of spending."
    return "The Balanced Spender", "Na hero, na villain. Bas ek aam aadmi jo paisa udaata hai."
