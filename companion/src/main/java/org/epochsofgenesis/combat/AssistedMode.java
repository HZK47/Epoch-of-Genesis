package org.epochsofgenesis.combat;

/**
 * Assisted mode for story bosses (BOS-001): 50% health, 40% less damage, longer warnings; the
 * progression item always drops and the kill counts as an authentic victory (Armour Ceiling
 * included); half the loot rolls, no trophy or title. It is chosen at the summon point, or with an
 * Accord Sigil within 30 s of a structure boss fight starting. The warning multiplier is an agent
 * default (spec only says "longer").
 */
public final class AssistedMode {
    public static final double HEALTH_MULTIPLIER = 0.5D;
    public static final double DAMAGE_MULTIPLIER = 0.6D;
    public static final double WARNING_TIME_MULTIPLIER = 1.5D;
    public static final double LOOT_ROLL_MULTIPLIER = 0.5D;
    public static final int SIGIL_WINDOW_SECONDS = 30;

    /** How a fight finished, as far as rewards are concerned. */
    public record Rewards(boolean progressionItem, boolean authenticVictory, double lootRollMultiplier,
                          boolean trophy, boolean title) {}

    private AssistedMode() {}

    public static double scaledBossHealth(double normalHealth) {
        return normalHealth * HEALTH_MULTIPLIER;
    }

    public static double scaledBossDamage(double normalDamage) {
        return normalDamage * DAMAGE_MULTIPLIER;
    }

    public static long scaledWarningTicks(long normalTicks) {
        return Math.round(normalTicks * WARNING_TIME_MULTIPLIER);
    }

    /** Assisted mode may be chosen at the summon point, or by Accord Sigil within 30 s of the fight starting. */
    public static boolean sigilStillValid(long fightStartTick, long nowTick) {
        long elapsed = nowTick - fightStartTick;
        return elapsed >= 0 && elapsed <= (long) SIGIL_WINDOW_SECONDS * 20L;
    }

    /** Stack size kept from an ordinary loot drop in Assisted mode: half the rolls, rounded down. */
    public static int lootCount(int count) {
        return (int) Math.floor(count * LOOT_ROLL_MULTIPLIER);
    }

    public static Rewards rewards(boolean assisted) {
        return assisted ? new Rewards(true, true, LOOT_ROLL_MULTIPLIER, false, false)
                : new Rewards(true, true, 1.0D, true, true);
    }
}
