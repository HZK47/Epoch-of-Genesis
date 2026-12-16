package org.epochsofgenesis.combat;

/**
 * Situational damage multipliers (PVP-006), pure logic. Gliding players take extra projectile
 * damage in PvE and PvP alike; the bonus is a validated configuration value.
 */
public final class ExposureRules {
    /** {@code glidingProjectileBonus} is the extra fraction taken (0.25 means 25% more). */
    public record Config(double glidingProjectileBonus) {
        public static final Config DEFAULTS = new Config(0.25D);

        public Config {
            if (!(glidingProjectileBonus >= 0.0D) || glidingProjectileBonus > 10.0D) {
                throw new IllegalArgumentException("glidingProjectileBonus out of range: " + glidingProjectileBonus);
            }
        }
    }

    private final Config config;

    public ExposureRules(Config config) {
        this.config = config;
    }

    /** Damage after exposure effects, applied before any ceiling clamp. */
    public double adjust(double damage, boolean victimGliding, boolean projectile) {
        if (victimGliding && projectile) {
            return damage * (1.0D + config.glidingProjectileBonus());
        }
        return damage;
    }
}
