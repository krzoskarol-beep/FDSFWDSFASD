package pl.glosnybudzik.alarm;

import java.util.Locale;
import java.util.Random;

/**
 * Zadanie do rozwiązania przed wyłączeniem alarmu: {@code a × b + c}. Wystarczająco trudne,
 * żeby się rozbudzić, ale do policzenia w głowie w kilkanaście sekund.
 */
public final class Challenge {

    public final int a, b, c;

    public Challenge(int a, int b, int c) {
        this.a = a;
        this.b = b;
        this.c = c;
    }

    public static Challenge random(Random r) {
        return new Challenge(3 + r.nextInt(7), 11 + r.nextInt(9), 10 + r.nextInt(90));
    }

    public int answer() {
        return a * b + c;
    }

    public String question() {
        return String.format(Locale.ROOT, "%d × %d + %d = ?", a, b, c);
    }

    /** Akceptuje odpowiedź ze spacjami dookoła; wszystko inne niż poprawna liczba to błąd. */
    public boolean check(String input) {
        if (input == null) return false;
        try {
            return Integer.parseInt(input.trim()) == answer();
        } catch (NumberFormatException e) {
            return false;
        }
    }
}
