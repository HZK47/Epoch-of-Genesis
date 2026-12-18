package org.epochsofgenesis.combat;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class FeUpkeepTest {
    @Test
    void coveredOnlyWhenTheWholeCostWasPaid() {
        assertTrue(FeUpkeep.covered(50, 50));
        assertTrue(FeUpkeep.covered(80, 50));
        assertFalse(FeUpkeep.covered(49, 50));
        assertFalse(FeUpkeep.covered(0, 50));
    }

    @Test
    void aZeroCostDisablesTheUpkeep() {
        assertFalse(FeUpkeep.covered(100, 0));
    }
}
