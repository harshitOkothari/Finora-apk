package com.finora.app;

import java.util.regex.Pattern;

/**
 * Decides which text messages Finora may send to your server. Privacy first: only messages from named senders (like AX-HDFCBK, never a phone number
 * or a friend), only ones that look like a money alert, and never one-time passwords or codes.
 */
final class SmsFilter {
    private SmsFilter() {}

    private static final Pattern AMOUNT = Pattern.compile("(?i)((rs\\.?|inr|\u20B9)\\s?|(debited|credited|withdrawn|spent|paid|sent|received|transferred)\\s+(by|for|of)\\s+)[\\d,]+(\\.\\d{1,2})?");
    private static final Pattern WORDS = Pattern.compile("(?i)\\b(debited|credited|spent|withdrawn|paid|sent|purchase|payment|received|refund|transferred)\\b");
    private static final Pattern STRONG = Pattern.compile("(?i)\\b(debited|credited|withdrawn|spent)\\b");
    private static final Pattern OTP_WORD = Pattern.compile("(?i)(\\botp\\b|one[- ]time|verification code|\\bcvv\\b|passcode)");
    private static final Pattern CODE_VALUE = Pattern.compile("(?i)\\b(otp|code|pin|passcode)\\b\\W{0,12}(is\\W{0,3})?\\d{4,8}\\b");

    /** Bank and wallet alerts come from a name containing letters. People and shortcodes made only of digits are ignored. */
    static boolean isBankSender(String address) {
        if (address == null) return false;
        for (int i = 0; i < address.length(); i++) {
            if (Character.isLetter(address.charAt(i))) return true;
        }
        return false;
    }

    static boolean isBankMessage(String body) {
        if (body == null || body.length() > 1000) return false;
        if (!AMOUNT.matcher(body).find() || !WORDS.matcher(body).find()) return false;
        if (CODE_VALUE.matcher(body).find()) return false;                       // "OTP is 123456"
        if (OTP_WORD.matcher(body).find() && !STRONG.matcher(body).find()) return false; // an OTP text that merely mentions an amount
        return true;
    }
}
