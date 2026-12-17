package org.epochsofgenesis.combat;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class EchoDamperRulesTest {
    @Test void suppressesOnlyWhileOn() {
        assertTrue(EchoDamperRules.suppresses(true, 100L, 0L));
        assertFalse(EchoDamperRules.suppresses(false, 100L, 0L));
    }

    @Test void attackingBreaksItForThreeSeconds() {
        long until = EchoDamperRules.brokenUntil(100L);
        assertEquals(160L, until);
        assertFalse(EchoDamperRules.suppresses(true, 159L, until));
        assertTrue(EchoDamperRules.suppresses(true, 160L, until));
    }
}
