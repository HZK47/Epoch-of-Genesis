package org.epochsofgenesis.progression;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class EraGatesTest {
    @Test
    void everyGateHasAtLeastTwoRoutes() {
        for (int era = 2; era <= 8; era++) {
            assertTrue(EraGates.routesOpening(era) >= 2, "era " + era + " needs two routes");
        }
    }

    @Test
    void aRouteAdvancesOnlyFromTheEraBefore() {
        var ok = EraGates.complete(1, "era1_create_processing");
        assertTrue(ok.accepted());
        assertEquals(2, ok.era());
        assertFalse(EraGates.complete(1, "era2_machine_grid").accepted()); // skips a gate
        assertFalse(EraGates.complete(2, "era1_magic_processing").accepted()); // already past it
        assertFalse(EraGates.complete(1, "nonsense").accepted());
    }

    @Test
    void anyRouteOfAGateWorks() {
        assertEquals(3, EraGates.complete(2, "era2_colony_power_plant").era());
        assertEquals(3, EraGates.complete(2, "era2_magic_generators").era());
    }
}
