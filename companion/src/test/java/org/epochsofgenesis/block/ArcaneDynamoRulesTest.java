package org.epochsofgenesis.block;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class ArcaneDynamoRulesTest {
    @Test void atLeastTenPercentIsLost() {
        assertTrue(ArcaneDynamoRules.NET_FE_PER_SOURCE <= ArcaneDynamoRules.RAW_FE_PER_SOURCE * 90 / 100);
        assertEquals(180, ArcaneDynamoRules.NET_FE_PER_SOURCE);
        assertEquals(1_800, ArcaneDynamoRules.feFor(10));
        assertEquals(0, ArcaneDynamoRules.feFor(-5));
    }

    @Test void pullIsCappedPerSecondAndByFreeBuffer() {
        assertEquals(100, ArcaneDynamoRules.sourceToPull(0));
        assertEquals(0, ArcaneDynamoRules.sourceToPull(ArcaneDynamoRules.CAPACITY_FE));
        assertEquals(1, ArcaneDynamoRules.sourceToPull(ArcaneDynamoRules.CAPACITY_FE - 180));
        assertEquals(0, ArcaneDynamoRules.sourceToPull(ArcaneDynamoRules.CAPACITY_FE - 179));
    }
}
