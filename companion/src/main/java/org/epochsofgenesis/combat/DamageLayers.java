package org.epochsofgenesis.combat;

/**
 * Pure model of the defence layer order (DMG-001..003, GAD-005): Kinetic Ward, Aegis Nullifier,
 * Kinetic Dampener, then Protection enchantments and armour (which {@link CombatCaps} handles).
 *
 * <p>No NeoForge types and no state: the caller owns per-player budgets, recharge timers and Heat.
 * Gadget numbers are defaults from the specification; they belong in validated configuration when
 * the gadget content exists. Hearts are 2 damage points.
 */
public final class DamageLayers {
    /** FE, in whole FE, charged by the specification. */
    public static final long NULLIFIER_FE_PER_POINT = 1_000_000L;
    public static final long DAMPENER_FE_PER_HEART = 50_000L;
    public static final long WARD_FE = 5_000_000L;
    public static final int WARD_HEAT = 15;
    public static final int NULLIFIER_HEAT = 10;
    public static final int DAMPENER_HEAT = 2;

    private DamageLayers() {}

    /** Aegis Nullifier tier: budget of points cancelled per minute. Tier 0 means none worn. */
    public static double nullifierBudgetPerMinute(int tier) {
        return switch (tier) {
            case 1 -> 1_000.0D;
            case 2 -> 10_000.0D;
            case 3 -> 100_000.0D;
            default -> 0.0D;
        };
    }

    /** Kinetic Dampener tier: fraction of every hit cancelled. Tier 0 means none worn. */
    public static double dampenerFraction(int tier) {
        return switch (tier) {
            case 1 -> 0.20D;
            case 2 -> 0.40D;
            case 3 -> 0.60D;
            default -> 0.0D;
        };
    }

    /**
     * One hit's inputs. {@code fallBonus} is the part of {@code damage} that comes from fall distance
     * (DMG-003) and must not exceed it. {@code wardReady} says the Ward is worn and recharged;
     * {@code nullifierBudgetLeft} is the points still cancellable this minute (0 when none worn).
     */
    public record Hit(double damage, double fallBonus, boolean wardReady, double nullifierBudgetLeft,
                      int dampenerTier) {
        public Hit {
            if (damage < 0.0D || fallBonus < 0.0D || fallBonus > damage || nullifierBudgetLeft < 0.0D) {
                throw new IllegalArgumentException("invalid hit: damage=" + damage + " fallBonus=" + fallBonus
                        + " budget=" + nullifierBudgetLeft);
            }
        }
    }

    /** Result after the three gadget layers; the remainder still faces Protection and armour. */
    public record Result(double afterWard, double afterNullifier, double afterDampener,
                         boolean wardUsed, double nullifierCancelled, double dampenerCancelled,
                         long feCost, int heat) {
        public double remaining() {
            return afterDampener;
        }
    }

    public static Result apply(Hit hit) {
        long fe = 0L;
        int heat = 0;
        double afterWard = hit.damage();
        boolean wardUsed = false;
        if (hit.wardReady() && hit.fallBonus() > 0.0D) {
            afterWard = hit.damage() - hit.fallBonus() / 2.0D; // halves only the fall bonus, base untouched
            wardUsed = true;
            fe += WARD_FE;
            heat += WARD_HEAT;
        }
        double nullified = Math.min(afterWard, hit.nullifierBudgetLeft());
        double afterNullifier = afterWard - nullified;
        if (nullified > 0.0D) {
            fe += Math.round(nullified * NULLIFIER_FE_PER_POINT);
            heat += NULLIFIER_HEAT;
        }
        double dampened = afterNullifier * dampenerFraction(hit.dampenerTier());
        double afterDampener = afterNullifier - dampened;
        if (dampened > 0.0D) {
            fe += Math.round(dampened / 2.0D * DAMPENER_FE_PER_HEART);
            heat += DAMPENER_HEAT;
        }
        return new Result(afterWard, afterNullifier, afterDampener, wardUsed, nullified, dampened, fe, heat);
    }
}
