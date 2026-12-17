package org.epochsofgenesis.block;

/** Pure rules of the Chrono Anchor (ITM-001): one chunk held loaded for one hour, paid in FE up front. */
public final class ChronoAnchorRules {
    public static final long DURATION_TICKS = 72_000L;
    public static final int COST_FE = 20_000_000;
    public static final int CAPACITY_FE = 40_000_000;
    /** How often an anchor checks whether its hour has run out. */
    public static final int CHECK_INTERVAL_TICKS = 20;

    private ChronoAnchorRules() {}

    public static boolean canActivate(boolean active, int storedFe) {
        return !active && storedFe >= COST_FE;
    }

    /** A tick of 0 means "never activated". */
    public static boolean isActive(long activeUntil, long now) {
        return activeUntil > now;
    }

    public static long newExpiry(long now) {
        return now + DURATION_TICKS;
    }

    /** Whole minutes left, rounded up, for the player message. */
    public static long minutesLeft(long activeUntil, long now) {
        return Math.max(0L, (activeUntil - now + 1_199L) / 1_200L);
    }
}
