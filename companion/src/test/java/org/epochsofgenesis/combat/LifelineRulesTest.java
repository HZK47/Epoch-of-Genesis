package org.epochsofgenesis.combat;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class LifelineRulesTest {
    @Test
    void charmLeavesTwoHeartsAndIsSingleUse() {
        LifelineRules.Revive r = LifelineRules.forTier(LifelineRules.CHARM, 20.0D);
        assertEquals(4.0D, r.healthPoints());
        assertTrue(r.consumedOnUse());
        assertEquals(0L, r.feCost());
    }

    @Test
    void phoenixCoilGivesFourHeartsTwoSecondsResistanceAndTenMinuteCooldown() {
        LifelineRules.Revive r = LifelineRules.forTier(LifelineRules.PHOENIX_COIL, 20.0D);
        assertEquals(8.0D, r.healthPoints());
        assertEquals(40, r.resistanceTicks());
        assertEquals(2_000_000L, r.feCost());
        assertEquals(10L * 60L * 20L, r.cooldownTicks());
        assertFalse(r.consumedOnUse());
    }

    @Test
    void continuityAnchorHealsHalfClearsEffectsAndGivesThreeSecondsImmunity() {
        LifelineRules.Revive r = LifelineRules.forTier(LifelineRules.CONTINUITY_ANCHOR, 40.0D);
        assertEquals(20.0D, r.healthPoints());
        assertEquals(60, r.immunityTicks());
        assertTrue(r.clearsEffects());
        assertEquals(50_000_000L, r.feCost());
        assertEquals(20L * 60L * 20L, r.cooldownTicks());
    }

    @Test
    void reviveNeverExceedsMaxHealthAndUnknownTiersGiveNothing() {
        assertEquals(3.0D, LifelineRules.forTier(LifelineRules.CHARM, 3.0D).healthPoints());
        assertNull(LifelineRules.forTier(0, 20.0D));
        assertThrows(IllegalArgumentException.class, () -> LifelineRules.forTier(1, 0.0D));
    }

    @Test
    void onlyTheStrongestWornLifelineCounts() {
        assertEquals(LifelineRules.PHOENIX_COIL, LifelineRules.strongest(LifelineRules.CHARM, LifelineRules.PHOENIX_COIL));
        assertEquals(0, LifelineRules.strongest());
    }
}
