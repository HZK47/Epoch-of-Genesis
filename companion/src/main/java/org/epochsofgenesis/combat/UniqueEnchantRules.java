package org.epochsofgenesis.combat;

/**
 * Per-level values of the unique enchantments (ENC-004). The spec says the exact values are a
 * proposal; these are agent defaults (AD-010). Pure, no NeoForge types.
 */
public final class UniqueEnchantRules {
    public static final int MAX_LEVEL = 5;
    /** Resonant: FE added to the worn gadget cells per level on every hit. */
    public static final long RESONANT_FE_PER_LEVEL = 20_000_000L;
    /** Phoenix Bond: share of Lifeline cooldown removed per level (V = 25%, the spec's figure). */
    public static final double PHOENIX_BOND_PER_LEVEL = 0.05D;

    /** Anchored: knockback resistance gained per level per second spent standing still. */
    public static final double ANCHORED_PER_LEVEL_PER_SECOND = 0.02D;
    /** Anchored stops growing after this many still seconds (V reaches full resistance at 10 s). */
    public static final int ANCHORED_MAX_SECONDS = 10;

    private UniqueEnchantRules() {}

    /** Anchored: knockback resistance (0 to 1) after {@code stillSeconds} without moving. */
    public static double anchoredResistance(int level, int stillSeconds) {
        int seconds = Math.max(0, Math.min(stillSeconds, ANCHORED_MAX_SECONDS));
        return Math.min(1.0D, ANCHORED_PER_LEVEL_PER_SECOND * clampLevel(level) * seconds);
    }

    public static long resonantFe(int level) {
        return RESONANT_FE_PER_LEVEL * clampLevel(level);
    }

    /** Cooldown after Phoenix Bond: {@code cooldownTicks} reduced by 5% per level, never below zero. */
    public static long phoenixBondCooldown(long cooldownTicks, int level) {
        double kept = 1.0D - PHOENIX_BOND_PER_LEVEL * clampLevel(level);
        return Math.max(0L, Math.round(cooldownTicks * kept));
    }

    private static int clampLevel(int level) {
        return Math.max(0, Math.min(level, MAX_LEVEL));
    }
}
