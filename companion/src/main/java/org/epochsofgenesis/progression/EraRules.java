package org.epochsofgenesis.progression;

/**
 * Pure era arithmetic (RTE-001 foundation). Eight eras, numbered 1 to 8; the world sits in exactly one.
 * Advancing never skips backwards on its own: {@link #advance} only raises the era, while an administrator
 * may {@link #set} any valid era. No NeoForge types.
 */
public final class EraRules {
    public static final int FIRST = 1;
    public static final int LAST = 8;
    /** Cross-dimension Waystone jumps open in Era III (TRV-001). */
    public static final int DIMENSIONAL_TRAVEL_ERA = 3;

    private EraRules() {}

    public static boolean isValid(int era) {
        return era >= FIRST && era <= LAST;
    }

    public static int clamp(int era) {
        return Math.max(FIRST, Math.min(LAST, era));
    }

    /** The era after a gate is passed: never lower than {@code current}, never above the last era. */
    public static int advance(int current, int reached) {
        return clamp(Math.max(clamp(current), reached));
    }

    public static boolean reached(int current, int required) {
        return clamp(current) >= required;
    }
}
