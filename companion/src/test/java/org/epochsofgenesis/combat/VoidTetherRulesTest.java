package org.epochsofgenesis.combat;

import static org.junit.jupiter.api.Assertions.assertEquals;

import org.epochsofgenesis.combat.VoidTetherRules.Trigger;
import org.junit.jupiter.api.Test;

class VoidTetherRulesTest {
    private static final long LONG_AGO = -1_000_000L;

    @Test void voidFallsAlwaysTriggerEvenInCombat() {
        assertEquals(Trigger.VOID, VoidTetherRules.decide(true, true, 20.0D, 20.0D, 100L, 99L, LONG_AGO));
    }

    @Test void lowHealthTriggersOnlyOutsideCombat() {
        assertEquals(Trigger.LOW_HEALTH, VoidTetherRules.decide(false, false, 3.0D, 20.0D, 1000L, LONG_AGO, LONG_AGO));
        assertEquals(Trigger.NONE, VoidTetherRules.decide(false, true, 3.0D, 20.0D, 1000L, LONG_AGO, LONG_AGO));
        assertEquals(Trigger.NONE, VoidTetherRules.decide(false, false, 3.0D, 20.0D, 1000L, 800L, LONG_AGO));
        assertEquals(Trigger.LOW_HEALTH, VoidTetherRules.decide(false, false, 3.0D, 20.0D, 1000L, 700L, LONG_AGO));
    }

    @Test void healthAboveFifteenPercentDoesNothing() {
        assertEquals(Trigger.NONE, VoidTetherRules.decide(false, false, 3.1D, 20.0D, 1000L, LONG_AGO, LONG_AGO));
    }

    @Test void fiveMinuteCooldownBlocksBothTriggers() {
        assertEquals(Trigger.NONE, VoidTetherRules.decide(true, false, 20.0D, 20.0D, 5000L, LONG_AGO, 0L));
        assertEquals(Trigger.VOID, VoidTetherRules.decide(true, false, 20.0D, 20.0D, 6000L, LONG_AGO, 0L));
    }
}
