package org.epochsofgenesis.combat;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.List;
import org.junit.jupiter.api.Test;

class ToggleBitsTest {
    @Test void togglingFlipsOneGadgetOnly() {
        int mask = ToggleBits.toggled(0, UtilityGadget.GRAV_ANCHOR);
        assertTrue(ToggleBits.isOn(mask, UtilityGadget.GRAV_ANCHOR));
        assertFalse(ToggleBits.isOn(mask, UtilityGadget.PRESSURE_SEAL));
        assertEquals(0, ToggleBits.toggled(mask, UtilityGadget.GRAV_ANCHOR));
    }

    @Test void withSetsAndClears() {
        int mask = ToggleBits.with(ToggleBits.with(0, UtilityGadget.ECHO_DAMPER, true), UtilityGadget.PRESSURE_SEAL, true);
        assertEquals(List.of(UtilityGadget.PRESSURE_SEAL, UtilityGadget.ECHO_DAMPER), ToggleBits.active(mask));
        assertEquals(List.of(UtilityGadget.PRESSURE_SEAL), ToggleBits.active(ToggleBits.with(mask, UtilityGadget.ECHO_DAMPER, false)));
    }

    @Test void allFourteenGadgetsFitInTheMask() {
        assertTrue(UtilityGadget.values().length <= 31);
    }
}
