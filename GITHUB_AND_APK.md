# Get the Finora APK from GitHub (no hosting, nothing to install on your PC)

Finora runs fully on the phone, so there is nothing to host and no settings to add.

## 1. Put the code on GitHub (repo: https://github.com/harshitOkothari/Finora)
1. On github.com create the repository `finora` as **Private**, with "Add a README" unticked. (Private matters: the signing key is inside.)
2. Unzip `finora.zip`. Open the folder that directly contains `android`, `tests` and the hidden `.github` folder.
3. Open PowerShell in that folder and run:

```
.\push-to-github.ps1
```
It sets up git, points it at your repository, commits and pushes. If GitHub already has an older version and the push is rejected, run `.\push-to-github.ps1 -Force`: it replaces everything on GitHub with this folder (old files are removed too). Run the same command again after every change you want to publish. A browser window asks you to sign in to GitHub on the first push.

Without the script, the same thing by hand:
```
git init
git branch -M main
git add .
git commit -m "Finora"
git remote add origin https://github.com/harshitOkothari/Finora.git
git push -u origin main
```
- "Please tell me who you are": run `git config --global user.name "Your Name"` and `git config --global user.email "you@example.com"`, then commit again.
- "rejected" or "unrelated histories": the repository was created with a README. Run `git pull origin main --allow-unrelated-histories`, then push again.
- Before the commit, `git status` must list `.github/workflows/android.yml`. If it does not, the APK will not build.

## 2. Build the APK
1. Open the repository's **Actions** tab. If it asks, click **I understand my workflows, enable them**.
2. Choose **Build Android APK**, click **Run workflow**. (It also runs by itself on every push to main.)
3. Wait about 5 to 10 minutes (the first run downloads Android tools). A green tick means success.
4. Download the APK: https://github.com/harshitOkothari/Finora/releases (file **Finora.apk**), or the **Finora-apk** artifact at the bottom of the finished run in https://github.com/harshitOkothari/Finora/actions.

If the run turns red, open it, click the failed step, copy the red text and send it to me.

## 3. Install on your phone
1. Open **Finora.apk** on the phone. Allow "install unknown apps" for your browser or Files app when Android asks.
2. Open Finora and type your name. That is the whole sign-up.
3. Settings → **This phone** → turn on **Capture bank SMS automatically** → Allow SMS.
   If Android blocks it: App info → ⋮ → **Allow restricted settings** → Permissions → SMS → Allow.
4. Press **Send a test**. A notification appears. Tap it to see the small card.
5. Settings → turn on **Reminders** and allow notifications. Set battery to **Unrestricted** for Finora so Android does not stop it.

## Automation (two ways, use either or both)
Finora never saves the same payment twice, so you can switch both on.

**A. Automatic capture** (Settings → Automation → Automatic capture): Finora receives each bank message itself, saves the entry, and posts a notification with **Edit** and **Undo**.

**B. Samsung Modes and Routines** (Settings → Automation → Samsung Modes and Routines):
1. Switch it on in Finora and allow SMS.
2. Settings → Modes and Routines → Routines → **+**.
3. If: **Notification received** (or Message received) from **Messages** containing `debited`. Make more routines for `credited` and `spent`.
4. Then: **Open app or do app action** → **Finora** → **Auto-add the latest bank message**.
5. Back in Finora press **Test the routine**. Bank messages from the last 10 minutes are saved; if there are none, the small add card opens.
Samsung does not pass the message text to the routine, so Finora reads the last few minutes of your inbox when the routine runs and keeps only bank alerts.

**Why no popup over other apps?** Android only allows that with the "display over other apps" power, which banking apps such as YONO SBI warn about. Finora uses a heads-up notification, a widget, a tile and shortcuts instead.

## Reminders to people who owe you money
Open a person → **Message**: add their number, switch **Remind automatically** on or off for that person only, choose **how often** (near the due date, weekly, 15 days, monthly), and set the **interest** you charge (% per year or per month). Interest is simple interest on the principal only. Every message states the principal, the interest so far and the total. Edit the wording in Settings → Reminders to people (`{name} {amount} {principal} {interest} {total} {rate} {date} {sender} {new_interest}`). Allow "Send SMS" once; texts go from your SIM and normal charges apply.

## Wrap
Home → **Your week, wrapped** (or Settings → Your Wrap). Tap right for next, left for back, hold to pause. The last slide saves a picture you can share. Every Sunday the weekly notification opens it. Settings → Your Wrap → *Roast lines* turns the jokes off.

## Contacts
When you lend, start typing a name: matching contacts show up, and choosing one brings their phone number (Finora asks for contacts permission only at that moment). *Pick from contacts* opens your phone's own list and needs no permission. In a person's reminder sheet Finora also looks for their number by itself.

## Smart alerts
Budget alerts (at 80% and when over) and a Sunday weekly summary. Settings → Smart alerts. Settings → Your data also saves a **CSV** you can open in Excel.

## Quick add (manual entry) from anywhere
- **Widget**: Settings → Automation → Quick add on your home screen → Add the widget. One tap opens the card over your home screen.
- **Side key double press (Samsung)**: Settings → Advanced features → Side button → Double press → Open app → **Finora Quick**. **Pixel**: Settings → System → Gestures → Quick Tap → Open app → Finora Quick.
- **Double-tap** an empty spot on Home (inside the app only; Android does not let apps watch taps elsewhere without banned powers).
- Swipe down twice, tap the pencil, drag the **Quick add** tile in. Then one tap from any app.
- Press and hold the Finora icon → **Quick add**.
- Settings → This phone → **Quick add notification** keeps a tap-to-add notification in your shade.

## Updating later
Change files, push to main, wait for the build, install the new APK over the old one. Your data stays, because every build is signed with the same key (`android/app/finora-release.keystore`).

## Important
- Your data exists **only on the phone**. Uninstalling the app or clearing its storage deletes it. Use Settings → **Save a backup file** now and then.
- Only the last 3 months of payments are kept. Save a PDF report for a month before it drops off.
- Samsung/Android only. There is no iPhone version.
