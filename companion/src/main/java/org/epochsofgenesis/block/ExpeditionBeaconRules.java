package org.epochsofgenesis.block;

/** Pure rules of the Expedition Beacon (ITM-001): a realm-camp respawn point with a 30 minute cooldown. */
public final class ExpeditionBeaconRules {
    public static final long COOLDOWN_TICKS = 36_000L;
    /** Marks "never respawned here". */
    public static final long NEVER = Long.MIN_VALUE;

    private ExpeditionBeaconRules() {}

    /** True if a player may respawn at the beacon now; a beacon never used before is always available. */
    public static boolean available(long lastRespawn, long now) {
        return lastRespawn == NEVER || now - lastRespawn >= COOLDOWN_TICKS;
    }

    public static long minutesLeft(long lastRespawn, long now) {
        if (available(lastRespawn, now)) {
            return 0L;
        }
        return (lastRespawn + COOLDOWN_TICKS - now + 1_199L) / 1_200L;
    }
}
