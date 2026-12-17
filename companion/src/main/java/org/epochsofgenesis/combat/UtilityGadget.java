package org.epochsofgenesis.combat;

/**
 * The utility gadgets of the pack design doc's gadget table (GAD-006): FE per use and Heat per use.
 * Continuous gadgets (per-second cost) are listed with {@code perSecond = true}; their FE and Heat are per second.
 * Values are the doc's starting numbers.
 */
public enum UtilityGadget {
    CLEANSE_INJECTOR(40_000L, 35.0D, false),
    STIM_PROJECTOR(30_000L, 25.0D, false),
    MEDI_BEAM(5_000L, 4.0D, true),
    DISRUPTOR(30_000L, 30.0D, false),
    GRAV_ANCHOR(2_000L, 3.0D, true),
    GRAVITY_SNARE(35_000L, 40.0D, false),
    BLINK_MODULE(20_000L, 30.0D, false),
    GRAPPLE_COIL(10_000L, 15.0D, false),
    REPULSOR_PULSE(25_000L, 35.0D, false),
    THERMAL_REGULATOR(1_000L, 1.0D, true),
    PRESSURE_SEAL(1_000L, 1.0D, true),
    ECHO_DAMPER(2_000L, 2.0D, true),
    VOID_TETHER(100_000L, 60.0D, false),
    SURVEY_SCANNER(5_000L, 5.0D, false);

    private final long fe;
    private final double heat;
    private final boolean perSecond;

    UtilityGadget(long fe, double heat, boolean perSecond) {
        this.fe = fe;
        this.heat = heat;
        this.perSecond = perSecond;
    }

    public long fe() {
        return fe;
    }

    public double heat() {
        return heat;
    }

    public boolean perSecond() {
        return perSecond;
    }
}
