package org.epochsofgenesis.combat;

/** The pack's own physics scale (UNIT-003): 1 J = 2.5 FE for megaproject formulas, separate from Mekanism's internal rate. */
public final class PhysicsScale {
    public static final double FE_PER_JOULE = 2.5D;

    private PhysicsScale() {}

    public static double joulesToFe(double joules) {
        return joules * FE_PER_JOULE;
    }

    public static double feToJoules(double fe) {
        return fe / FE_PER_JOULE;
    }

    /** Whole FE for a Joule amount, rounded half up and never negative. */
    public static long wholeFe(double joules) {
        return Math.max(0L, Math.round(joulesToFe(joules)));
    }
}
