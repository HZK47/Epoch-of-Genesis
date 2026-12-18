package org.epochsofgenesis.combat;

/**
 * One hazard meter step per second (AD-043 numbers): exposure adds 4, a safe second removes 8, a countermeasure
 * stops the rise and drains 20 a second. At 100 the hazard hurts for 2 health a second.
 */
public final class HazardMeter {
    public static final double MAX = 100.0D;
    public static final double RISE_PER_SECOND = 4.0D;
    public static final double DECAY_PER_SECOND = 8.0D;
    public static final double COUNTER_DRAIN_PER_SECOND = 20.0D;
    public static final double DAMAGE_PER_SECOND = 2.0D;

    private HazardMeter() {}

    public static double next(double meter, boolean exposed, boolean countered) {
        return next(meter, exposed, countered, 0.0D);
    }

    /** As {@link #next(double, boolean, boolean)}, with gear that cuts the rise by {@code riseReduction} (0 to 1, AD-059). */
    public static double next(double meter, boolean exposed, boolean countered, double riseReduction) {
        double value;
        if (countered) {
            value = meter - COUNTER_DRAIN_PER_SECOND;
        } else if (exposed) {
            value = meter + RISE_PER_SECOND * (1.0D - Math.max(0.0D, Math.min(1.0D, riseReduction)));
        } else {
            value = meter - DECAY_PER_SECOND;
        }
        return Math.max(0.0D, Math.min(MAX, value));
    }

    public static double damage(double meter) {
        return meter >= MAX ? DAMAGE_PER_SECOND : 0.0D;
    }
}
