package org.epochsofgenesis.combat;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class DamageLayersTest {
    private static final double EPS = 1e-9D;

    @Test
    void workedExampleThroughTheGadgetLayers() {
        // DMG-002: 3,000 smash with a 2,800 fall bonus -> Ward 1,600 -> Nullifier I 600 -> Dampener III 240.
        DamageLayers.Result r = DamageLayers.apply(new DamageLayers.Hit(3000, 2800, true, 1000, 3));
        assertEquals(1600.0D, r.afterWard(), EPS);
        assertEquals(600.0D, r.afterNullifier(), EPS);
        assertEquals(240.0D, r.remaining(), EPS);
        assertTrue(r.wardUsed());
        assertEquals(1000.0D, r.nullifierCancelled(), EPS);
        assertEquals(360.0D, r.dampenerCancelled(), EPS);
    }

    @Test
    void workedExampleEndsAt24AtNinetyPercentArmourAnd96AtSixty() {
        double remaining = DamageLayers.apply(new DamageLayers.Hit(3000, 2800, true, 1000, 3)).remaining();
        CombatCaps caps = new CombatCaps(CombatCaps.Config.DEFAULTS);
        // Armour that would stop everything is held to the ceiling tier: 90% leaves 24, 60% leaves 96.
        double wantsAll = remaining;
        assertEquals(24.0D, remaining
                - caps.capArmourReduction(wantsAll, remaining, remaining, CombatCaps.CeilingTier.PRIMORDIAL_DRAGON), EPS);
        assertEquals(96.0D, remaining
                - caps.capArmourReduction(wantsAll, remaining, remaining, CombatCaps.CeilingTier.BASE), EPS);
    }

    @Test
    void wardHalvesOnlyTheFallBonus() {
        // DMG-003: base 200 untouched, bonus 2,800 -> 1,400.
        assertEquals(1600.0D, DamageLayers.apply(new DamageLayers.Hit(3000, 2800, true, 0, 0)).remaining(), EPS);
        // A hit with no fall bonus is unchanged and does not spend the Ward.
        DamageLayers.Result plain = DamageLayers.apply(new DamageLayers.Hit(500, 0, true, 0, 0));
        assertEquals(500.0D, plain.remaining(), EPS);
        assertFalse(plain.wardUsed());
        assertEquals(0L, plain.feCost());
    }

    @Test
    void nullifierCancelsOnlyWhatTheBudgetAllows() {
        DamageLayers.Result partial = DamageLayers.apply(new DamageLayers.Hit(1600, 0, false, 1000, 0));
        assertEquals(600.0D, partial.remaining(), EPS);
        assertEquals(1000L * DamageLayers.NULLIFIER_FE_PER_POINT, partial.feCost());
        assertEquals(DamageLayers.NULLIFIER_HEAT, partial.heat());
        DamageLayers.Result whole = DamageLayers.apply(new DamageLayers.Hit(300, 0, false, 1000, 0));
        assertEquals(0.0D, whole.remaining(), EPS);
        assertEquals(300.0D, whole.nullifierCancelled(), EPS);
    }

    @Test
    void dampenerFractionsAndCost() {
        assertEquals(80.0D, DamageLayers.apply(new DamageLayers.Hit(100, 0, false, 0, 1)).remaining(), EPS);
        assertEquals(60.0D, DamageLayers.apply(new DamageLayers.Hit(100, 0, false, 0, 2)).remaining(), EPS);
        DamageLayers.Result r = DamageLayers.apply(new DamageLayers.Hit(100, 0, false, 0, 3));
        assertEquals(40.0D, r.remaining(), EPS);
        // 60 points = 30 hearts at 50 kFE each.
        assertEquals(30L * DamageLayers.DAMPENER_FE_PER_HEART, r.feCost());
        assertEquals(DamageLayers.DAMPENER_HEAT, r.heat());
    }

    @Test
    void noGadgetsMeansNoChangeAndNoCost() {
        DamageLayers.Result r = DamageLayers.apply(new DamageLayers.Hit(42, 10, false, 0, 0));
        assertEquals(42.0D, r.remaining(), EPS);
        assertEquals(0L, r.feCost());
        assertEquals(0, r.heat());
    }

    @Test
    void tierTablesMatchTheSpecification() {
        assertEquals(1_000.0D, DamageLayers.nullifierBudgetPerMinute(1), EPS);
        assertEquals(10_000.0D, DamageLayers.nullifierBudgetPerMinute(2), EPS);
        assertEquals(100_000.0D, DamageLayers.nullifierBudgetPerMinute(3), EPS);
        assertEquals(0.0D, DamageLayers.nullifierBudgetPerMinute(0), EPS);
        assertEquals(0.6D, DamageLayers.dampenerFraction(3), EPS);
        assertEquals(0.0D, DamageLayers.dampenerFraction(9), EPS);
    }

    @Test
    void rejectsImpossibleHits() {
        assertThrows(IllegalArgumentException.class, () -> new DamageLayers.Hit(10, 11, true, 0, 0));
        assertThrows(IllegalArgumentException.class, () -> new DamageLayers.Hit(-1, 0, true, 0, 0));
        assertThrows(IllegalArgumentException.class, () -> new DamageLayers.Hit(10, 0, true, -1, 0));
    }
}
