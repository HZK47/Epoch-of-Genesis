package org.epochsofgenesis.travel;

/**
 * Pure Relay Gate cost model (TRV-004): FE by distance, multiplied across dimensions, with a base
 * cooldown plus a cross-dimension penalty. No NeoForge types. The spec leaves the FE per block to
 * Mekanism's own configuration, so {@code fePerBlock} here is a proposed default, not a decision.
 */
public final class RelayGateRules {
    private final Config config;

    public RelayGateRules(Config config) {
        this.config = config;
    }

    /**
     * @param fePerBlock               FE per block jumped (proposed default 2, unspecified by the spec)
     * @param crossDimensionMultiplier cost multiplier across dimensions (spec: 4)
     * @param baseCooldownSeconds      cooldown after any jump (spec: 60)
     * @param dimensionPenaltySeconds  extra cooldown across dimensions (spec: 60)
     */
    public record Config(long fePerBlock, int crossDimensionMultiplier, int baseCooldownSeconds,
                         int dimensionPenaltySeconds) {
        public static final Config DEFAULTS = new Config(2L, 4, 60, 60);

        public Config {
            if (fePerBlock < 0 || crossDimensionMultiplier < 1 || baseCooldownSeconds < 0 || dimensionPenaltySeconds < 0) {
                throw new IllegalArgumentException("invalid relay gate config");
            }
        }
    }

    public record Cost(long feCost, int cooldownSeconds) {}

    public Cost price(double distanceBlocks, boolean crossDimension) {
        if (!(distanceBlocks >= 0.0D) || Double.isInfinite(distanceBlocks)) {
            throw new IllegalArgumentException("distanceBlocks must be finite and >= 0");
        }
        long fe = Math.round(distanceBlocks * config.fePerBlock());
        if (crossDimension) {
            fe = Math.multiplyExact(fe, (long) config.crossDimensionMultiplier());
        }
        int cooldown = config.baseCooldownSeconds() + (crossDimension ? config.dimensionPenaltySeconds() : 0);
        return new Cost(fe, cooldown);
    }
}
