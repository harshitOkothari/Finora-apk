# Finora

A private money tracker that lives **entirely on your Android phone**.

- No server, no account, no internet permission. Your data is in a private database inside the app.
- Keeps the **last 3 months** of payments and removes older ones automatically (people, loans, reminders and card balances are kept).
- Reads bank SMS on the phone and **saves the entry by itself** (UPI, credit and debit). A notification lets you **Edit** or **Undo**. Prefer to confirm each one? Switch off *Save payments automatically*.
- **Texts people who owe you money** by itself: on or off per person, how often per person, optional simple interest on the principal, and every message shows principal + interest + total. The formal message is yours to edit.
- **Samsung Modes and Routines** works as a real automation (a routine opens Finora, Finora saves the bank message), next to automatic capture.
- **Wrap**: a Spotify-style story of your week or month (total, top category, #1 payee, biggest spend, danger day, late-night habits, money in/out, a personality verdict) with count-ups, typewriter roast lines in Hinglish, and a shareable picture. Roasts can be switched off. The Sunday notification opens it.
- **Contacts**: type a name when you lend and your contacts appear with their numbers (permission asked only then), or pick one from the phone's own list. The number is kept for reminders.
- **Home-screen widget**, side-key double press, quick tile, budget alerts, weekly summary, CSV export, finance-themed start-up animation.
- Safe next to banking apps (YONO SBI etc.): no accessibility service, no screen overlay, no screen capture, no internet. A *Privacy screen* option blocks screenshots.
- **Quick add** from anywhere: double-tap an empty spot on Home, the pull-down **Quick add** tile, press-and-hold the icon, or an optional notification.
- Lend and split, card bills, reminders, budgets, investments, PDF **Statement of Account** named `Transactions_<Month>_<Year>.pdf` (ruled ledger with Date, Particulars, Mode, Dr, Cr and running balance, totals, summaries by head of account and mode, then a declaration with signature and a round seal; saved to Downloads), backup file.

## How it is built

| Part | Where |
|---|---|
| Screens (HTML/CSS/JS, work offline) | `android/app/src/main/assets/` |
| Money logic, database, PDF (Python, runs inside the app with Chaquopy) | `android/app/src/main/python/` |
| Android shell: SMS, notifications, tile, file saving | `android/app/src/main/java/com/finora/app/` |
| APK build on GitHub | `.github/workflows/android.yml` |
| Tests | `tests/` |

The screens talk to the Python through `assets/js/native.js`. Every `/api/...` request is answered by `local_api.py` from the phone's own SQLite file.

## Run the tests (optional, on a computer with Python 3.11+)

    pip install pypdf playwright      # optional: PDF text checks and the browser UI test (reportlab is bundled in the app folder)
    python tests/test_parser.py
    python tests/test_core.py
    python tests/test_local.py
    python tests/test_manifest.py  # guards: no accessibility/overlay/internet powers
    python tests/ui_harness.py     # needs: playwright install chromium

To get the APK, follow **GITHUB_AND_APK.md**.
