package org.epochsofgenesis.combat;

/**
 * Pure speed ceilings (CAP-008): walking at most {@code walkMultiplier} times the vanilla walking
 * speed and flying at most {@code flightMultiplier} times the vanilla flying speed. No NeoForge types.
 * Gliding (Elytra) speed is not an attribute and is not covered.
 */
public final class SpeedCaps {
    /** Vanilla player walking speed attribute (0.1). */
    public static final double VANILLA_WALK_SPEED = 0.1D;
    /** Vanilla player flying speed (0.05). */
    public static final double VANILLA_FLY_SPEED = 0.05D;

    /** @param walkMultiplier spec: 3; @param flightMultiplier spec: 4. */
    public record Config(double walkMultiplier, double flightMultiplier) {
        public static final Config DEFAULTS = new Config(3.0D, 4.0D);

        public Config {
            if (!(walkMultiplier >= 1.0D) || !(flightMultiplier >= 1.0D)
                    || Double.isInfinite(walkMultiplier) || Double.isInfinite(flightMultiplier)) {
                throw new IllegalArgumentException("speed multipliers must be finite and >= 1");
            }
        }
    }

    private final Config config;

    public SpeedCaps(Config config) {
        this.config = config;
    }

    public double maxWalkSpeed() {
        return VANILLA_WALK_SPEED * config.walkMultiplier();
    }

    public double maxFlySpeed() {
        return VANILLA_FLY_SPEED * config.flightMultiplier();
    }

    /** Amount by which an uncapped movement speed value exceeds the ceiling (0 when within it). */
    public double walkExcess(double uncappedSpeed) {
        return Math.max(0.0D, uncappedSpeed - maxWalkSpeed());
    }

    public double clampFlySpeed(double requested) {
        return Math.min(requested, maxFlySpeed());
    }
}
