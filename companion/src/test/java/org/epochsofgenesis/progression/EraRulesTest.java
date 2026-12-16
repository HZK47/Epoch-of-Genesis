package org.epochsofgenesis.progression;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class EraRulesTest {
    @Test
    void validErasAreOneToEight() {
        assertFalse(EraRules.isValid(0));
        assertTrue(EraRules.isValid(1));
        assertTrue(EraRules.isValid(8));
        assertFalse(EraRules.isValid(9));
    }

    @Test
    void advancingNeverLowersOrOverflows() {
        assertEquals(3, EraRules.advance(2, 3));
        assertEquals(3, EraRules.advance(3, 1));
        assertEquals(8, EraRules.advance(7, 99));
        assertEquals(1, EraRules.advance(-5, 0));
    }

    @Test
    void reachedComparesAgainstTheRequiredEra() {
        assertFalse(EraRules.reached(2, EraRules.DIMENSIONAL_TRAVEL_ERA));
        assertTrue(EraRules.reached(3, EraRules.DIMENSIONAL_TRAVEL_ERA));
        assertTrue(EraRules.reached(8, EraRules.DIMENSIONAL_TRAVEL_ERA));
    }
}
