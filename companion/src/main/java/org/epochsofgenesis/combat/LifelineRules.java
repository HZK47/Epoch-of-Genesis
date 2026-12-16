package org.epochsofgenesis.combat;

/**
 * Pure revive rules for the three Lifeline gadgets (LIF-002). No NeoForge types. Only one Lifeline
 * works at a time; the caller passes the strongest worn tier. FE and cooldown are carried here so the
 * adapter can enforce them once the batteries and per-player timers exist.
 */
public final class LifelineRules {
    public static final int CHARM = 1;
    public static final int PHOENIX_COIL = 3;
    public static final int CONTINUITY_ANCHOR = 6;

    /**
     * @param healthPoints      health after revive (half hearts), at most the player's maximum
     * @param resistanceTicks   Resistance effect after revive (0 for none)
     * @param immunityTicks     full damage immunity after revive (0 for none)
     * @param clearsEffects     whether active effects are cleared
     * @param feCost            FE drawn from the worn battery (0 for the single-use Charm)
     * @param cooldownTicks     cooldown before another revive (0 for the single-use Charm)
     * @param consumedOnUse     whether the item is destroyed on use
     */
    public record Revive(double healthPoints, int resistanceTicks, int immunityTicks, boolean clearsEffects,
                         long feCost, long cooldownTicks, boolean consumedOnUse) {}

    private LifelineRules() {}

    /** Returns the revive for a tier, or {@code null} when the tier is not a Lifeline (0 means none worn). */
    public static Revive forTier(int tier, double maxHealth) {
        if (!(maxHealth > 0.0D) || Double.isInfinite(maxHealth)) {
            throw new IllegalArgumentException("maxHealth must be finite and > 0");
        }
        return switch (tier) {
            case CHARM -> new Revive(Math.min(4.0D, maxHealth), 0, 0, false, 0L, 0L, true);
            case PHOENIX_COIL -> new Revive(Math.min(8.0D, maxHealth), 40, 0, false, 2_000_000L, 12_000L, false);
            case CONTINUITY_ANCHOR -> new Revive(maxHealth / 2.0D, 0, 60, true, 50_000_000L, 24_000L, false);
            default -> null;
        };
    }

    /** The strongest worn Lifeline tier wins (only one works at a time). */
    public static int strongest(int... tiers) {
        int best = 0;
        for (int tier : tiers) {
            best = Math.max(best, tier);
        }
        return best;
    }
}
