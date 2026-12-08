package com.finora.app;

public class SmsFilterTest {
    static int fails = 0;
    static void check(String name, boolean cond) { System.out.println((cond ? "PASS " : "FAIL ") + name); if (!cond) fails++; }
    static boolean ok(String sender, String body) { return SmsFilter.isBankSender(sender) && SmsFilter.isBankMessage(body); }
    public static void main(String[] a) {
        check("UPI debit alert is accepted", ok("AX-HDFCBK", "Rs 450.00 debited from a/c XX1234 to swiggy@upi on 13-11-26. UPI Ref 123456789."));
        check("'Sent Rs' alert is accepted", ok("VM-HDFCBK", "Sent Rs.250.00 from HDFC Bank A/C *1234 To RAMESH KUMAR On 12/11/26 Ref 4321 Not You? Call 18002586161"));
        check("credit card spend is accepted", ok("JD-HDFCBK", "Spent Rs.1,299 on HDFC Bank Credit Card XX5566 at AMAZON on 12-NOV-26. Avl Limit: Rs.45,000"));
        check("credit alert is accepted", ok("AD-SBIUPI", "Dear Customer, Rs 5000.00 credited to A/c XX4321 by UPI from ankit@ybl. Avl Bal Rs 10000"));
        check("a real alert that ends with 'never share OTP' is still accepted", ok("AX-ICICIB", "INR 2,000.00 spent on ICICI Bank Card XX9988 at Uber. Never share OTP, PIN or CVV with anyone."));
        check("ATM withdrawal is accepted", ok("AX-SBIINB", "Rs.500 withdrawn from A/c XX1111 at ATM on 12-11-26. Avl bal Rs 3000"));
        check("OTP message for a payment is BLOCKED", !ok("AX-HDFCBK", "Your OTP is 482913 for payment of Rs 1,299 at Amazon. Do not share."));
        check("OTP with the code after the amount is BLOCKED", !ok("AX-HDFCBK", "OTP for payment of Rs 500 is 4821. Valid for 10 mins."));
        check("'one time password' message is BLOCKED", !ok("AX-HDFCBK", "Your one time password for payment Rs 750 is 993311"));
        check("verification code with no amount is BLOCKED", !ok("AX-GOOGLE", "Your verification code is 123456"));
        check("a friend's text with an amount is BLOCKED (sender is a phone number)", !ok("+919876543210", "I sent you Rs 500 for dinner, paid already"));
        check("a short code made only of digits is BLOCKED", !ok("56767", "Rs 500 debited from your account"));
        check("promotions without a money-movement word are BLOCKED", !ok("AX-OFFERS", "Get Rs 500 cashback on your next recharge. Shop now!"));
        check("null and empty are safe", !SmsFilter.isBankSender(null) && !SmsFilter.isBankMessage(null) && !SmsFilter.isBankMessage(""));
        check("very long messages are ignored", !SmsFilter.isBankMessage("Rs 500 debited " + "x".repeat(1200)));
        System.out.println(fails == 0 ? "\nALL SMS FILTER CHECKS PASSED" : "\n" + fails + " FAILED");
        System.exit(fails == 0 ? 0 : 1);
    }
}
