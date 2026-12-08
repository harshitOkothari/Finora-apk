package com.finora.app;

import java.text.NumberFormat;
import java.util.Locale;

final class Money {
    private Money() {}

    static String inr(double v) {
        NumberFormat f = NumberFormat.getIntegerInstance(new Locale("en", "IN"));
        return "\u20B9" + f.format(Math.round(v));
    }
}
