package org.epochsofgenesis.events;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class WhistleGateTest {
    @Test
    void matchesOnlyDragonMountsWhistles() {
        assertTrue(WhistleGate.isWhistle("dmr", "dragon_whistle"));
        assertTrue(WhistleGate.isWhistle("dmr", "dragon_whistle.blue"));
        assertFalse(WhistleGate.isWhistle("abyssalplanet", "abyssal_whistle"));
        assertFalse(WhistleGate.isWhistle("dmr", "dragon_egg"));
    }

    @Test
    void blocksBelowEraFive() {
        assertTrue(WhistleGate.blocked(4));
        assertFalse(WhistleGate.blocked(5));
        assertFalse(WhistleGate.blocked(8));
    }
}
