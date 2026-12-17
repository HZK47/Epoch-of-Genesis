package org.epochsofgenesis.combat;

/**
 * Per-player defence gadget state (GAD-002, GAD-005): the Heat meter, belt shutdown, the Aegis
 * Nullifier's per-minute budget and the Kinetic Ward's recharge, around {@link DamageLayers}.
 *
 * <p>Deterministic: time is a caller-supplied game tick (20 per second), never a clock. FE is not
 * modelled here; {@link DamageLayers.Result#feCost()} tells the caller what to draw. Interpretations
 * not stated by the specification: Heat keeps venting during a shutdown and the belt resumes after
 * 8 s whatever the meter then reads, and the hit that fills the meter is still fully defended.
 */
public final class GadgetState {
    public static final double HEAT_LIMIT = 100.0D;
    public static final double HEAT_VENT_PER_TICK = 5.0D / 20.0D;
    public static final long SHUTDOWN_TICKS = 8L * 20L;
    public static final long NULLIFIER_WINDOW_TICKS = 60L * 20L;
    public static final long WARD_RECHARGE_TICKS = 30L * 20L;

    private final int nullifierTier;
    private final int dampenerTier;
    private final boolean wardWorn;

    private double heat;
    private long heatTick;
    private long shutdownUntil = Long.MIN_VALUE;
    private long budgetWindowStart = Long.MIN_VALUE;
    private double budgetUsed;
    private long wardReadyAt = Long.MIN_VALUE;

    public GadgetState(int nullifierTier, int dampenerTier, boolean wardWorn) {
        this.nullifierTier = nullifierTier;
        this.dampenerTier = dampenerTier;
        this.wardWorn = wardWorn;
    }

    /** Run one hit through the worn gadgets at {@code tick} and update Heat, budget and recharge. */
    public DamageLayers.Result onHit(long tick, double damage, double fallBonus) {
        return onHit(tick, damage, fallBonus, Long.MAX_VALUE);
    }

    /**
     * Same, but the gadgets only act if {@code availableFe} covers the hit's whole FE cost (GAD-004,
     * agent default AD-007: all or nothing). An underfunded hit passes through untouched and changes no
     * budget, recharge or Heat, so a spare gadget or a recharged cell can take over on the next hit.
     */
    public DamageLayers.Result onHit(long tick, double damage, double fallBonus, long availableFe) {
        vent(tick);
        DamageLayers.Result none = DamageLayers.apply(new DamageLayers.Hit(damage, fallBonus, false, 0.0D, 0));
        if (tick < shutdownUntil) {
            return none;
        }
        DamageLayers.Result result = DamageLayers.apply(new DamageLayers.Hit(damage, fallBonus,
                wardWorn && tick >= wardReadyAt, nullifierBudgetLeft(tick), dampenerTier));
        if (result.feCost() > availableFe) {
            return none;
        }
        if (result.wardUsed()) {
            wardReadyAt = tick + WARD_RECHARGE_TICKS;
        }
        if (result.nullifierCancelled() > 0.0D) {
            spendBudget(tick, result.nullifierCancelled());
        }
        heat = Math.min(HEAT_LIMIT, heat + result.heat());
        if (heat >= HEAT_LIMIT) {
            shutdownUntil = tick + SHUTDOWN_TICKS;
        }
        return result;
    }

    /**
     * Fire a utility gadget (GAD-006, GAD-002): refused while the belt is shut down or if {@code availableFe}
     * does not cover its FE cost; otherwise it adds its Heat and may trip the shutdown. Returns true if it fired.
     */
    public boolean useUtility(long tick, UtilityGadget gadget, long availableFe) {
        vent(tick);
        if (tick < shutdownUntil || gadget.fe() > availableFe) {
            return false;
        }
        heat = Math.min(HEAT_LIMIT, heat + gadget.heat());
        if (heat >= HEAT_LIMIT) {
            shutdownUntil = tick + SHUTDOWN_TICKS;
        }
        return true;
    }

    public double heat(long tick) {
        vent(tick);
        return heat;
    }

    public boolean isShutDown(long tick) {
        return tick < shutdownUntil;
    }

    public double nullifierBudgetLeft(long tick) {
        double budget = DamageLayers.nullifierBudgetPerMinute(nullifierTier);
        if (budgetWindowStart != Long.MIN_VALUE && tick - budgetWindowStart < NULLIFIER_WINDOW_TICKS) {
            budget -= budgetUsed;
        }
        return Math.max(0.0D, budget);
    }

    private void spendBudget(long tick, double points) {
        if (budgetWindowStart == Long.MIN_VALUE || tick - budgetWindowStart >= NULLIFIER_WINDOW_TICKS) {
            budgetWindowStart = tick;
            budgetUsed = 0.0D;
        }
        budgetUsed += points;
    }

    private void vent(long tick) {
        if (tick > heatTick) {
            heat = Math.max(0.0D, heat - (tick - heatTick) * HEAT_VENT_PER_TICK);
        }
        heatTick = Math.max(heatTick, tick);
    }
}
