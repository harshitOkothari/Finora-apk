/* Privacy policy, terms and contact. Finora keeps everything on your phone, and these texts say so in plain words. */
const CONTACT_EMAIL = 'notes.piles@gmail.com';
const LEGAL_UPDATED = '29 November 2026';
const LEGAL = {
  privacy: { title: 'Privacy Policy', intro: 'Finora helps you track your own money. It works entirely on your phone. This page explains what the app stores, what it can read, and the choices you have.', sections: [
    ['The short version', { ul: [
      'Your payments, cards, people, loans and reminders are saved <b>only on this phone</b>, in a private database that other apps cannot open.',
      'Finora has <b>no account, no server and no internet permission</b>. It cannot upload your data, even by mistake.',
      'It does not use accessibility services, screen overlays or screen capture, so it does not behave like the apps banking apps warn about.',
      'We do not run analytics, ads or trackers, and we never see your information.']}],
    ['Who we are', { p: `Finora is made and run by its owner. You can reach us at ${CONTACT_EMAIL}. Because your data never reaches us, we cannot look up, recover or delete it for you.` }],
    ['What the app stores on your phone', { ul: [
      '<b>What you add:</b> payments and income (amount, date, who or where, category, notes, payment method), cards (a name and the last 4 digits only), people you lend to or split with, loan terms such as interest and repayment dates, budgets, reminders and investments.',
      '<b>Your name</b>, which you type the first time you open the app.',
      '<b>For people who owe you money:</b> their name, the phone number you add, the interest you set, and when each reminder was last sent.',
      '<b>Bank messages, only if you turn on automatic capture:</b> the app reads the amount, shop and card from a bank SMS on the phone. The text of that message is kept with the entry so you can check it.',
      '<b>Settings:</b> your light or dark choice and, if you turn on app lock, a scrambled copy of your PIN.']}],
    ['What the app can read, and what it ignores', { ul: [
      'If you allow <b>SMS permission</b>, Android shows the app each new text message. Finora looks at the sender and the wording right away. It keeps a message only when it comes from a named sender (like a bank, never a phone number) and looks like a money alert.',
      'Chats with friends, one-time passwords (OTPs), codes and promotions are ignored and thrown away at once. They are never saved.',
      '<b>Samsung Modes and Routines (optional):</b> if you choose it, Finora can also read the last few minutes of your inbox when your routine opens it. Again only bank alerts are kept. This uses a separate permission that you grant yourself.',
      '<b>Sending texts (optional):</b> if you switch on automatic reminders for a person, Finora sends them a text from your SIM, with your message. Your carrier’s SMS charges apply. Finora sends nothing else.',
      '<b>Contacts (optional):</b> if you allow it, Finora looks up your contacts while you type a name, to suggest the name and phone number. Contacts are not copied or stored. Only the number you choose for a person is saved, so reminders can reach them.',
      'You can turn each of these off in Settings or remove the permission in Android settings at any time.',
      'Finora also uses <b>notifications</b> (to show reminders and the quick card) and starts its reminder timer after your phone restarts.']}],
    ['What we never collect', { p: 'Full card numbers, CVV codes, card or bank PINs, OTPs, or your bank or UPI app passwords. Finora does not ask for your location, camera or microphone, and it never uploads your contacts. It never reads your inbox in the background: it only sees a message when it arrives, or, in routine mode, for a few minutes after your routine runs.' }],
    ['How long your data is kept', { ul: [
      'Finora keeps your <b>last 3 months</b> of payments and removes older payments automatically. A credit card’s unpaid balance is carried forward, so it stays correct.',
      'People, loans, budgets, reminders and investments are kept until you delete them.',
      'Uninstalling the app or clearing its storage deletes everything. Nothing is stored anywhere else.']}],
    ['Your choices and rights', { ul: [
      '<b>See and keep a copy:</b> Settings, then Your data, then Save a backup file. Monthly PDF reports are also saved from Settings and Stats.',
      '<b>Correct or delete:</b> edit or delete any entry, or use Erase all my entries in Settings.',
      '<b>Control access:</b> turn on app lock, and switch SMS capture and reminders on or off whenever you like.']}],
    ['Files you save and share', { p: 'When you save a PDF or backup, it goes to your phone’s Downloads folder. Anyone who can open your Downloads or whom you send the file to can read it. You can protect a PDF with a password in Settings. The WhatsApp reminder and email buttons open those apps on your phone, and what you send there is governed by them.' }],
    ['Security', { p: 'Your data stays inside the app’s private storage, protected by Android. App lock is a convenience that hides the screen. If someone can unlock your phone, or your phone is rooted or has no screen lock, they may be able to see your data, so please keep a screen lock on.' }],
    ['Children', { p: 'Finora is for people aged 18 and over.' }],
    ['Changes to this policy', { p: 'If we make important changes we will update the date above and show the new text in a new version of the app.' }],
    ['Contact', { p: `Questions or requests: ${CONTACT_EMAIL}.` }]] },
  terms: { title: 'Terms of Use', intro: 'These terms are the agreement between you and Finora. By using the app you agree to them. If you do not agree, please do not use it.', sections: [
    ['Who can use Finora', { p: 'You must be 18 or older and able to enter into a binding agreement.' }],
    ['What Finora is, and is not', { ul: [
      'Finora is a personal tool for tracking and understanding your own money, on your own phone.',
      'It is not a bank, a payment service, a lender, or a financial, tax or legal adviser. Finora never moves money.',
      'What you see is based on what you enter and on bank messages the app can read. Amounts can be wrong if a message is unusual or you made a typing mistake, so please check important figures against your bank statement.']}],
    ['Your data', { p: 'Your records belong to you and stay on your phone. You are responsible for the information you enter, including names and details of other people, and for keeping your own backups. Because nothing is stored on a server, deleted or lost data cannot be recovered by us.' }],
    ['3-month history', { p: 'Finora keeps your last 3 months of payments and removes older ones automatically. Save a backup file or a PDF report before a month drops off if you want to keep it.' }],
    ['Using Finora fairly', { p: 'Please do not:', ul: ['break the law or use Finora to record or hide illegal activity;', 'copy, resell or reverse engineer the app, or remove its notices;', 'use it in a way that harms others.'] }],
    ['Reminders and notifications', { p: 'We try to make reminders arrive on time, but phones can delay or block notifications, for example to save battery. Please do not rely on them as your only way of remembering a payment.' }],
    ['Availability and changes', { p: 'Finora is provided as it is. We may add, change or remove features in new versions.' }],
    ['No warranties', { p: 'To the fullest extent the law allows, Finora is provided “as is” and “as available”, without promises that it will be error-free, uninterrupted or suitable for a particular purpose.' }],
    ['Limit of liability', { p: 'To the fullest extent the law allows, we are not responsible for indirect or consequential losses, lost profits, or lost data. Finora is free, and our total responsibility for any claim is limited to the amount you paid for it, which is nothing.' }],
    ['Governing law', { p: 'These terms are governed by the laws of India, and the courts of India have jurisdiction.' }],
    ['Changes to these terms', { p: 'We may update these terms in a new version of the app. Continuing to use Finora after a change means you accept it.' }],
    ['Contact', { p: `Questions about these terms: ${CONTACT_EMAIL}.` }]] },
};
function legalHtml(k) {
  const d = LEGAL[k];
  return `<p class="when">Last updated ${LEGAL_UPDATED}</p><p>${d.intro}</p>` + d.sections.map(([h, b], i) => `<h4>${i + 1}. ${h}</h4>${b.p ? `<p>${b.p}</p>` : ''}${b.ul ? `<ul>${b.ul.map(x => `<li>${x}</li>`).join('')}</ul>` : ''}`).join('');
}
function legalSheet(k) { openSheet(`<h3>${LEGAL[k].title}</h3><div class="doc">${legalHtml(k)}</div><button class="btn ghost small mt" style="margin-top:18px" onclick="closeSheet()">Close</button>`); }
const gmailLink = (subject, body) => `https://mail.google.com/mail/?view=cm&fs=1&to=${CONTACT_EMAIL}&su=${encodeURIComponent(subject)}&body=${encodeURIComponent(body)}`;
const mailtoLink = (subject, body) => `mailto:${CONTACT_EMAIL}?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(body)}`;
/* Finora has no internet permission, so it cannot send a message itself. It opens your own email app with the message filled in. */
function contactSheet() {
  openSheet(`<h3>Contact us</h3><p class="mu">Questions, ideas, bugs or feedback. Write your message here and your email app opens with it ready to send.</p>
    <label>Your message</label><textarea id="ct-msg" rows="5" maxlength="2000" placeholder="Tell us what is on your mind. For a bug, say what you tapped and what you expected."></textarea>
    <button class="btn" id="ct-ok" data-ok>${ic('mail', 18)} Write an email</button>
    <div class="mailrow" style="margin-top:14px"><span class="gi">${ic('mail', 18)}</span><span><b>${CONTACT_EMAIL}</b><small>We reply from this address</small></span></div>
    <div class="acts" style="margin-top:12px"><button type="button" class="btn ghost small g" onclick="copyText(CONTACT_EMAIL)">Copy address</button><button type="button" class="btn ghost small g" onclick="window.open(gmailLink('Finora help', $('#ct-msg').value))">Open Gmail</button></div>`);
  $('#ct-ok').onclick = () => { const m = $('#ct-msg').value.trim(); if (m.length < 5) return toast('Please write a short message'); window.open(mailtoLink('Finora message', m)); };
}
