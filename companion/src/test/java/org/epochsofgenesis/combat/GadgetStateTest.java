package org.epochsofgenesis.combat;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class GadgetStateTest {
    private static final double EPS = 1e-9D;

    @Test
    void heatVentsFivePerSecond() {
        GadgetState g = new GadgetState(0, 1, false);
        g.onHit(0, 100, 0); // Dampener I adds 2 Heat
        assertEquals(2.0D, g.heat(0), EPS);
        assertEquals(0.0D, g.heat(8), EPS); // 8 ticks vent 2.0 exactly
        assertEquals(0.0D, g.heat(1000), EPS); // never below zero
    }

    @Test
    void ninetyNineHeatKeepsWorkingAndOneHundredShutsTheBeltForEightSeconds() {
        // Ward (15) + Nullifier (10) per smash is 25 Heat; four smashes in the same tick reach 100.
        GadgetState g = new GadgetState(3, 0, false);
        for (int i = 0; i < 9; i++) {
            g.onHit(0, 100, 0); // 10 Heat each -> 90
        }
        assertEquals(90.0D, g.heat(0), EPS);
        assertFalse(g.isShutDown(0));
        DamageLayers.Result filling = g.onHit(0, 100, 0); // reaches 100: still defended, then shuts down
        assertEquals(0.0D, filling.remaining(), EPS);
        assertTrue(g.isShutDown(0));
        // During shutdown a hit passes through undefended and adds no Heat.
        DamageLayers.Result open = g.onHit(100, 100, 0);
        assertEquals(100.0D, open.remaining(), EPS);
        assertEquals(0, open.heat());
        assertTrue(g.isShutDown(159));
        assertFalse(g.isShutDown(160));
        assertEquals(0.0D, g.onHit(160, 100, 0).remaining(), EPS);
    }

    @Test
    void nullifierBudgetResetsAfterAMinute() {
        GadgetState g = new GadgetState(1, 0, false);
        assertEquals(600.0D, g.onHit(0, 1600, 0).remaining(), EPS); // spends 1,000 of 1,000
        assertEquals(0.0D, g.nullifierBudgetLeft(1), EPS);
        assertEquals(500.0D, g.onHit(1, 500, 0).remaining(), EPS); // nothing left to cancel
        assertEquals(0.0D, g.nullifierBudgetLeft(1199), EPS);
        assertEquals(1000.0D, g.nullifierBudgetLeft(1200), EPS);
        assertEquals(0.0D, g.onHit(1200, 400, 0).remaining(), EPS);
    }

    @Test
    void wardRechargesForThirtySeconds() {
        GadgetState g = new GadgetState(0, 0, true);
        assertEquals(1600.0D, g.onHit(0, 3000, 2800).remaining(), EPS);
        assertEquals(3000.0D, g.onHit(599, 3000, 2800).remaining(), EPS); // still recharging
        assertEquals(1600.0D, g.onHit(600, 3000, 2800).remaining(), EPS);
    }

    @Test
    void notWearingAWardMeansNoHalving() {
        assertEquals(3000.0D, new GadgetState(0, 0, false).onHit(0, 3000, 2800).remaining(), EPS);
    }

    @Test
    void workedExampleWithFullState() {
        GadgetState g = new GadgetState(1, 3, true);
        DamageLayers.Result r = g.onHit(0, 3000, 2800);
        assertEquals(240.0D, r.remaining(), EPS);
        // Ward 15 + Nullifier 10 + Dampener 2.
        assertEquals(27.0D, g.heat(0), EPS);
    }
}
