package org.epochsofgenesis.combat;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.epochsofgenesis.item.RealmGems;
import org.junit.jupiter.api.Test;

class HazardKindTest {
    @Test void everyHazardNamesARealRealm() {
        for (HazardKind kind : HazardKind.values()) {
            assertTrue(RealmGems.REALMS.contains(kind.realm()), kind + " names an unknown realm " + kind.realm());
        }
    }

    @Test void keysAreDistinctAndKeepTheHeatKey() {
        assertEquals("cdg_hazard_heat", HazardKind.HEAT.key());
        assertEquals(HazardKind.values().length, java.util.Arrays.stream(HazardKind.values()).map(HazardKind::key).distinct().count());
    }

    @Test
    void endEdgeNeedsTheEndAndMoreThanAThousandBlocksFromTheOrigin() {
        assertTrue(HazardKind.isEndEdge(true, 1001.0D, 0.0D));
        assertTrue(HazardKind.isEndEdge(true, 800.0D, -800.0D));
        assertTrue(!HazardKind.isEndEdge(true, 999.0D, 0.0D));
        assertTrue(!HazardKind.isEndEdge(false, 5000.0D, 5000.0D));
    }
}
