package org.epochsofgenesis.gear;

import java.util.random.RandomGenerator;

/**
 * Crafted-gear grades (GRD-001..003). Pure: modifiers, odds by Smithing level and the roll. Applying a
 * grade to an item and keeping it through repairs is NeoForge adapter work that does not exist yet.
 */
public final class GradeRules {
    public enum Grade {
        CRUDE(-0.10, -0.05, 0.10, -0.25),
        COMMON(0.0, 0.0, 0.0, 0.0),
        FINE(0.05, 0.03, -0.05, 0.15),
        SUPERIOR(0.10, 0.06, -0.10, 0.30),
        MASTERWORK(0.15, 0.10, -0.15, 0.50);

        public final double damage;
        public final double speed;
        public final double cooldown;
        public final double durability;

        Grade(double damage, double speed, double cooldown, double durability) {
            this.damage = damage;
            this.speed = speed;
            this.cooldown = cooldown;
            this.durability = durability;
        }
    }

    /** Who made the item (GRD-003). */
    public enum Maker { PLAYER, COLONY_BLACKSMITH, MACHINE }

    /** Odds in percent at Smithing 0, 25 and 50, in {@link Grade} order. */
    private static final double[][] ODDS = {
        {30, 60, 10, 0, 0},
        {5, 45, 35, 14, 1},
        {0, 20, 40, 30, 10},
    };
    private static final int[] KNOTS = {0, 25, 50};

    private GradeRules() {}

    /** Odds in percent (sum 100) for the Smithing level, linearly interpolated and clamped to 0..50. */
    public static double[] odds(int smithing) {
        int level = Math.max(0, Math.min(50, smithing));
        int upper = level <= KNOTS[1] ? 1 : 2;
        int lower = upper - 1;
        double t = (level - KNOTS[lower]) / (double) (KNOTS[upper] - KNOTS[lower]);
        double[] out = new double[5];
        for (int i = 0; i < 5; i++) {
            out[i] = ODDS[lower][i] + (ODDS[upper][i] - ODDS[lower][i]) * t;
        }
        return out;
    }

    /** Odds after the maker's limits: machines are always Common, colony Blacksmiths stop at Superior. */
    public static double[] oddsFor(Maker maker, int smithing) {
        double[] odds = odds(smithing);
        switch (maker) {
            case MACHINE -> {
                return new double[] {0, 100, 0, 0, 0};
            }
            case COLONY_BLACKSMITH -> {
                odds[Grade.SUPERIOR.ordinal()] += odds[Grade.MASTERWORK.ordinal()];
                odds[Grade.MASTERWORK.ordinal()] = 0;
                return odds;
            }
            default -> {
                return odds;
            }
        }
    }

    public static Grade roll(Maker maker, int smithing, RandomGenerator random) {
        double[] odds = oddsFor(maker, smithing);
        double pick = random.nextDouble() * 100.0;
        double running = 0;
        for (int i = 0; i < odds.length; i++) {
            running += odds[i];
            if (pick < running) {
                return Grade.values()[i];
            }
        }
        return Grade.COMMON; // floating-point residue only
    }
}
