package org.epochsofgenesis.travel;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.epochsofgenesis.travel.TravelTiers.Tier;
import org.junit.jupiter.api.Test;

class TravelTiersTest {
    @Test
    void tiersOpenInTheirEras() {
        assertTrue(TravelTiers.available(Tier.WAYSTONE, 1));
        assertFalse(TravelTiers.available(Tier.RELAY_GATE, 2));
        assertTrue(TravelTiers.available(Tier.RELAY_GATE, 3));
        assertFalse(TravelTiers.available(Tier.RIFT_ANCHOR, 5));
        assertTrue(TravelTiers.available(Tier.RIFT_ANCHOR, 6));
        assertTrue(TravelTiers.available(Tier.RIFT_ANCHOR, 8));
    }
}
