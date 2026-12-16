package org.epochsofgenesis.combat;

/**
 * Pure combat safety caps (CAP-002..CAP-007). Reduction values are fractions in [0, 1]. No
 * NeoForge types; adapters call these from damage and attribute events.
 */
public final class CombatCaps {
    /** Armour Ceiling tiers (CAP-004), raised only by the right dragon victory. */
    public enum CeilingTier {
        BASE(0.60D), REALM_DRAGON(0.75D), PRIMORDIAL_DRAGON(0.90D);

        private final double reduction;

        CeilingTier(double reduction) {
            this.reduction = reduction;
        }

        public double reduction() {
            return reduction;
        }
    }

    /**
     * @param maxDamagePerHit    CAP-002, default 10,000,000
     * @param maxProtection      CAP-003, default 0.50 (all Protection-type enchantments together)
     * @param maxBlockWithoutNullifier CAP-005, default 0.96
     * @param maxHealth          CAP-006, default 200
     * @param maxHealPerSecondFraction CAP-007, default 0.20 of max health per second
     */
    public record Config(double maxDamagePerHit, double maxProtection, double maxBlockWithoutNullifier,
                         double maxHealth, double maxHealPerSecondFraction) {
        public static final Config DEFAULTS = new Config(10_000_000D, 0.50D, 0.96D, 200D, 0.20D);

        public Config {
            requirePositive(maxDamagePerHit, "maxDamagePerHit");
            requireFraction(maxProtection, "maxProtection");
            requireFraction(maxBlockWithoutNullifier, "maxBlockWithoutNullifier");
            requirePositive(maxHealth, "maxHealth");
            requireFraction(maxHealPerSecondFraction, "maxHealPerSecondFraction");
        }

        private static void requirePositive(double v, String n) {
            if (!(v > 0.0D) || Double.isInfinite(v)) {
                throw new IllegalArgumentException(n + " must be finite and > 0");
            }
        }

        private static void requireFraction(double v, String n) {
            if (!(v >= 0.0D && v <= 1.0D)) {
                throw new IllegalArgumentException(n + " must be within [0, 1]");
            }
        }
    }

    private final Config config;

    public CombatCaps(Config config) {
        this.config = config;
    }

    /** CAP-002: a 20,000,000 hit lands as 10,000,000. NaN or negative damage becomes 0. */
    public double clampDamage(double damage) {
        if (!(damage > 0.0D)) {
            return 0.0D;
        }
        return Math.min(damage, config.maxDamagePerHit());
    }

    /** CAP-003: total reduction from all Protection-type enchantments. */
    public double clampProtection(double enchantmentReduction) {
        return clampFraction(enchantmentReduction, config.maxProtection());
    }

    /**
     * CAP-004: armour, toughness and Protection reductions are combined multiplicatively
     * (1 - (1-a)(1-p)) and then stopped at the player's ceiling.
     */
    public double clampArmour(double armourReduction, double protectionReduction, CeilingTier tier) {
        double a = clampFraction(armourReduction, 1.0D);
        double p = clampProtection(protectionReduction);
        double combined = 1.0D - (1.0D - a) * (1.0D - p);
        return Math.min(combined, tier.reduction());
    }

    /**
     * CAP-005: total blocked fraction. A Nullifier lifts the 96% limit; partial nullification
     * is handled by the caller before passing {@code reduction}.
     */
    public double clampBlock(double reduction, boolean hasNullifier) {
        double r = clampFraction(reduction, 1.0D);
        return hasNullifier ? r : Math.min(r, config.maxBlockWithoutNullifier());
    }

    /** CAP-006. */
    public double clampMaxHealth(double requested) {
        if (!(requested > 0.0D)) {
            return 1.0D;
        }
        return Math.min(requested, config.maxHealth());
    }

    /**
     * CAP-006 helper: how much to subtract from a max health value (computed WITHOUT the cap's own
     * modifier) so the result is at most the configured limit. Never negative.
     */
    public double maxHealthExcess(double uncappedMaxHealth) {
        if (!(uncappedMaxHealth > config.maxHealth())) {
            return 0.0D;
        }
        return uncappedMaxHealth - config.maxHealth();
    }

    /**
     * CAP-007: healing and life steal share a per-second budget of 20% of max health. Returns
     * the amount that may be applied given what was already healed in the current second.
     * Lifeline revives set health directly and must not call this.
     */
    public double allowHeal(double requested, double maxHealth, double healedThisSecond) {
        if (!(requested > 0.0D)) {
            return 0.0D;
        }
        double budget = Math.max(0.0D, maxHealth * config.maxHealPerSecondFraction() - Math.max(0.0D, healedThisSecond));
        return Math.min(requested, budget);
    }

    /**
     * CAP-004 at the armour stage. {@code reduction} is the damage points armour would remove,
     * {@code remaining} the damage entering the stage and {@code original} the damage before any
     * reduction. Total reduction from the original may not pass the ceiling.
     */
    public double capArmourReduction(double reduction, double remaining, double original, CeilingTier tier) {
        return Math.max(0.0D, Math.min(reduction, ceilingHeadroom(remaining, original, tier)));
    }

    /**
     * CAP-003 and CAP-004 at the enchantment stage. Protection removes at most
     * {@code maxProtection} of the damage entering the stage, and the running total from the
     * original damage may not pass the ceiling.
     */
    public double capEnchantmentReduction(double reduction, double remaining, double original, CeilingTier tier) {
        double protectionLimit = Math.max(0.0D, remaining) * config.maxProtection();
        return Math.max(0.0D, Math.min(reduction, Math.min(protectionLimit, ceilingHeadroom(remaining, original, tier))));
    }

    private static double ceilingHeadroom(double remaining, double original, CeilingTier tier) {
        double floor = Math.max(0.0D, original) * (1.0D - tier.reduction());
        return Math.max(0.0D, remaining - floor);
    }

    private static double clampFraction(double v, double ceiling) {
        if (!(v > 0.0D)) {
            return 0.0D;
        }
        return Math.min(v, ceiling);
    }
}
