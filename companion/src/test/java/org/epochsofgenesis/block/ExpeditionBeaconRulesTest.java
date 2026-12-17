package org.epochsofgenesis.block;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class ExpeditionBeaconRulesTest {
    @Test void aNewBeaconIsAlwaysAvailable() {
        assertTrue(ExpeditionBeaconRules.available(ExpeditionBeaconRules.NEVER, 0L));
    }

    @Test void cooldownIsThirtyMinutes() {
        assertFalse(ExpeditionBeaconRules.available(1_000L, 1_000L + 35_999L));
        assertTrue(ExpeditionBeaconRules.available(1_000L, 1_000L + 36_000L));
    }

    @Test void minutesLeftRoundUpAndEndAtZero() {
        assertEquals(30L, ExpeditionBeaconRules.minutesLeft(0L, 0L));
        assertEquals(1L, ExpeditionBeaconRules.minutesLeft(0L, 35_990L));
        assertEquals(0L, ExpeditionBeaconRules.minutesLeft(0L, 36_000L));
    }
}
