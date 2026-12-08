# Finora: status

## Tested here (Python 3.11/3.12, Chromium, Java 17 against the real Android API)
- All Java files compile against Android's real `android.jar` (Chaquopy and AndroidX WebKit were stubbed), and the SMS filter test passes.
- 12 real bank SMS formats (SBI, HDFC, ICICI, Axis, Kotak, Paytm, ATM, OTP, chat, promo) go through both the Java filter and the Python parser.
- `tests/test_manifest.py` fails if the app ever asks for accessibility, overlay, screen capture or internet (READ_SMS exists only for the optional routine scan).
- Wrap (numbers, roasts for every trend, empty week), every slide screenshotted and reviewed, tap navigation, PNG hand-off, contacts suggestions and number saved on lend: `tests/test_local.py`, `tests/ui_harness.py`.
- `tests/test_manifest.py` also parses every XML file, which caught a duplicate `launchMode` that would have broken the Gradle build.
- Interest (simple, on principal), per-person on/off and frequency, budget alerts, weekly summary and CSV are covered in `tests/test_local.py`.
- Money logic, SMS parser, 3-month purge with card balances carried forward, PDF report built without a server, backup file: `tests/test_core.py`, `tests/test_local.py`, `tests/test_parser.py`.
- The real screens in a browser wired to the real Python: first run, add payment, all tabs, settings, PDF/backup hand-off, contact email, double-tap, quick card: `tests/ui_harness.py`.

## NOT tested yet (needs a real phone)
- The Android build itself (Gradle + Chaquopy). The first GitHub run may need a small fix.
- Contacts lookup and the system contact picker on a real phone; saving/sharing the Wrap PNG.
- Sending reminder texts from a real SIM (needs the SEND_SMS permission; some banking apps may dislike SEND_SMS, switch the feature off if so).
- The routine scan on a real Samsung (One UI names for the trigger differ), and the widget/shortcut layout (XML is well-formed but never rendered).
- Reading real SMS on Samsung/other phones, notification timing, the Quick add tile, saving into Downloads.
- Startup speed of the Python inside the app on a low-end phone.
- Privacy policy and terms are plain-language drafts, not legal advice.
