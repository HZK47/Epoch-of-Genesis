package org.epochsofgenesis.combat;

/** Pure pull-velocity rule for the Grapple Coil (GAD-006): toward the anchor, faster when far, capped. */
public final class GrappleMath {
    public static final double MAX_SPEED = 1.8D;
    public static final double MIN_SPEED = 0.4D;
    public static final double MAX_LIGHT_MOB_HEALTH = 20.0D;

    private GrappleMath() {}

    /** Velocity vector {x, y, z} for a pull over the offset (dx, dy, dz); zero for a zero offset. */
    public static double[] pull(double dx, double dy, double dz) {
        double distance = Math.sqrt(dx * dx + dy * dy + dz * dz);
        if (distance < 1.0E-6D) {
            return new double[] {0.0D, 0.0D, 0.0D};
        }
        double speed = Math.max(MIN_SPEED, Math.min(MAX_SPEED, distance * 0.2D));
        return new double[] {dx / distance * speed, dy / distance * speed, dz / distance * speed};
    }

    /** Only mobs at or under 20 health (10 hearts) can be reeled in. */
    public static boolean isLightMob(double maxHealth) {
        return maxHealth <= MAX_LIGHT_MOB_HEALTH;
    }
}
