package org.epochsofgenesis.combat;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class UtilityGadgetTest {
    @Test void tableValuesMatchTheDesignDoc() {
        assertEquals(40_000L, UtilityGadget.CLEANSE_INJECTOR.fe());
        assertEquals(35.0D, UtilityGadget.CLEANSE_INJECTOR.heat());
        assertEquals(100_000L, UtilityGadget.VOID_TETHER.fe());
        assertTrue(UtilityGadget.MEDI_BEAM.perSecond());
        assertFalse(UtilityGadget.BLINK_MODULE.perSecond());
        assertEquals(14, UtilityGadget.values().length);
    }

    @Test void firingAddsHeatAndNeedsFe() {
        GadgetState state = new GadgetState(0, 0, false);
        assertFalse(state.useUtility(0L, UtilityGadget.CLEANSE_INJECTOR, 39_999L));
        assertEquals(0.0D, state.heat(0L));
        assertTrue(state.useUtility(0L, UtilityGadget.CLEANSE_INJECTOR, 40_000L));
        assertEquals(35.0D, state.heat(0L));
    }

    @Test void overheatingShutsTheBeltDownForEightSeconds() {
        GadgetState state = new GadgetState(0, 0, false);
        assertTrue(state.useUtility(0L, UtilityGadget.VOID_TETHER, Long.MAX_VALUE));
        assertFalse(state.isShutDown(1L));
        assertTrue(state.useUtility(0L, UtilityGadget.VOID_TETHER, Long.MAX_VALUE));
        assertTrue(state.isShutDown(1L));
        assertFalse(state.useUtility(10L, UtilityGadget.SURVEY_SCANNER, Long.MAX_VALUE));
        assertFalse(state.isShutDown(8L * 20L + 1L));
    }

    @Test void heatVentsFiveASecondBetweenUses() {
        GadgetState state = new GadgetState(0, 0, false);
        state.useUtility(0L, UtilityGadget.CLEANSE_INJECTOR, Long.MAX_VALUE);
        assertEquals(10.0D, state.heat(100L), 1e-9);
    }
}
