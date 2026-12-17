package org.epochsofgenesis.combat;

/** Echo Damper rule (GAD-006): vibrations are suppressed while on, except for 3 s after the wearer attacks. */
public final class EchoDamperRules {
    public static final long BREAK_TICKS = 3L * 20L;

    private EchoDamperRules() {}

    public static boolean suppresses(boolean on, long now, long brokenUntil) {
        return on && now >= brokenUntil;
    }

    public static long brokenUntil(long attackTick) {
        return attackTick + BREAK_TICKS;
    }
}
