package org.epochsofgenesis.combat;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class DurabilityCapsTest {
    @Test
    void onlyUnbreakableDamageableStacksOfNonCreativePlayersAreStripped() {
        assertTrue(DurabilityCaps.shouldStripUnbreakable(true, true, false));
        assertFalse(DurabilityCaps.shouldStripUnbreakable(true, true, true));
        assertFalse(DurabilityCaps.shouldStripUnbreakable(true, false, false));
        assertFalse(DurabilityCaps.shouldStripUnbreakable(false, true, false));
    }
}
