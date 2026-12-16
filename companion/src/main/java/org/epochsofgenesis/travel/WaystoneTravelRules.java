package org.epochsofgenesis.travel;

/**
 * Pure waystone travel cost model (TRV-002, TRV-003). No NeoForge types: a thin adapter will map
 * Waystones warp requirements onto these results. All numbers come from {@link Config}, which is
 * validated on construction so the server config can reject bad values at load time.
 */
public final class WaystoneTravelRules {
    private final Config config;

    public WaystoneTravelRules(Config config) {
        this.config = config;
    }

    /**
     * @param baseCooldownSeconds    cooldown applied to any jump beyond the free radius (spec: 30)
     * @param secondsPerTenBlocks    extra cooldown per 10 blocks of distance (spec: 1)
     * @param freeRadiusBlocks       jumps within this distance have no cooldown (spec: 100)
     * @param dimensionPenaltySeconds extra cooldown across dimensions (spec: 60)
     * @param feePerBlock            FE paid per block jumped (spec: 2)
     * @param xpPointsPerBlock       XP points per block; unspecified in the spec, proposed default 0.05
     * @param capacitorCapacityFe    capacity of a Waystone Capacitor (spec: 1 MFE)
     */
    public record Config(int baseCooldownSeconds, int secondsPerTenBlocks, int freeRadiusBlocks,
                         int dimensionPenaltySeconds, long feePerBlock, double xpPointsPerBlock,
                         long capacitorCapacityFe) {
        public static final Config DEFAULTS = new Config(30, 1, 100, 60, 2L, 0.05D, 1_000_000L);

        public Config {
            requireNonNegative(baseCooldownSeconds, "baseCooldownSeconds");
            requireNonNegative(secondsPerTenBlocks, "secondsPerTenBlocks");
            requireNonNegative(freeRadiusBlocks, "freeRadiusBlocks");
            requireNonNegative(dimensionPenaltySeconds, "dimensionPenaltySeconds");
            requireNonNegative(feePerBlock, "feePerBlock");
            requireNonNegative(capacitorCapacityFe, "capacitorCapacityFe");
            if (!(xpPointsPerBlock >= 0.0D) || Double.isInfinite(xpPointsPerBlock)) {
                throw new IllegalArgumentException("xpPointsPerBlock must be finite and >= 0");
            }
        }

        private static void requireNonNegative(long value, String name) {
            if (value < 0) {
                throw new IllegalArgumentException(name + " must be >= 0");
            }
        }
    }

    /** Result of pricing one jump. */
    public record Cost(long feCost, int xpPoints, int cooldownSeconds) {}

    public enum Refusal { NONE, INTERDIMENSIONAL_LOCKED, CAPACITOR_EMPTY }

    /**
     * Prices a jump. {@code distanceBlocks} is the horizontal distance and is ignored for the
     * distance term of cross-dimension jumps only in the sense that callers pass the coordinate
     * distance; the dimension penalty is added on top.
     */
    public Cost price(double distanceBlocks, boolean crossDimension) {
        if (!(distanceBlocks >= 0.0D) || Double.isInfinite(distanceBlocks)) {
            throw new IllegalArgumentException("distanceBlocks must be finite and >= 0");
        }
        long blocks = (long) Math.ceil(distanceBlocks);
        long fe = Math.multiplyExact(blocks, config.feePerBlock());
        int xp = (int) Math.min(Integer.MAX_VALUE, Math.round(distanceBlocks * config.xpPointsPerBlock()));
        long cooldown = 0;
        if (distanceBlocks > config.freeRadiusBlocks()) {
            cooldown = config.baseCooldownSeconds()
                    + (long) (blocks / 10L) * config.secondsPerTenBlocks();
        }
        if (crossDimension) {
            cooldown += config.dimensionPenaltySeconds();
        }
        return new Cost(fe, xp, (int) Math.min(Integer.MAX_VALUE, cooldown));
    }

    /**
     * Decides whether a jump may start. A dry or insufficient capacitor refuses the warp, and
     * interdimensional warps are refused until Era III.
     */
    public Refusal check(Cost cost, long capacitorStoredFe, boolean crossDimension, boolean eraThreeReached) {
        if (crossDimension && !eraThreeReached) {
            return Refusal.INTERDIMENSIONAL_LOCKED;
        }
        if (capacitorStoredFe < cost.feCost()) {
            return Refusal.CAPACITOR_EMPTY;
        }
        return Refusal.NONE;
    }
}
