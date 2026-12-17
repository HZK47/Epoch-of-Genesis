package org.epochsofgenesis.block;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class ChronoAnchorRulesTest {
    @Test void needsFullCostAndAnInactiveAnchor() {
        assertFalse(ChronoAnchorRules.canActivate(false, ChronoAnchorRules.COST_FE - 1));
        assertTrue(ChronoAnchorRules.canActivate(false, ChronoAnchorRules.COST_FE));
        assertFalse(ChronoAnchorRules.canActivate(true, ChronoAnchorRules.CAPACITY_FE));
    }

    @Test void lastsOneHour() {
        long expiry = ChronoAnchorRules.newExpiry(1_000L);
        assertTrue(ChronoAnchorRules.isActive(expiry, 1_000L + 71_999L));
        assertFalse(ChronoAnchorRules.isActive(expiry, 1_000L + 72_000L));
        assertFalse(ChronoAnchorRules.isActive(0L, 5L));
    }

    @Test void minutesRoundUp() {
        assertEquals(60L, ChronoAnchorRules.minutesLeft(72_000L, 0L));
        assertEquals(1L, ChronoAnchorRules.minutesLeft(10L, 0L));
        assertEquals(0L, ChronoAnchorRules.minutesLeft(0L, 5L));
    }
}
