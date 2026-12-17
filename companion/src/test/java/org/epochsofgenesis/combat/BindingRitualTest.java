package org.epochsofgenesis.combat;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

final class BindingRitualTest {
    @Test void onlyDraconicAndAboveHostTheRitual() {
        assertFalse(BindingRitual.anvilAllowsRitual(AnvilTiers.ARCANE));
        assertTrue(BindingRitual.anvilAllowsRitual(AnvilTiers.DRACONIC));
        assertTrue(BindingRitual.anvilAllowsRitual(AnvilTiers.PRIMORDIAL));
    }

    @Test void everyRequirementIsChecked() {
        int d = AnvilTiers.DRACONIC;
        assertEquals(BindingRitual.Outcome.OK, BindingRitual.check(true, d, 0, 30, true, true));
        assertEquals(BindingRitual.Outcome.ITEM_NOT_MARKED, BindingRitual.check(false, d, 0, 30, true, true));
        assertEquals(BindingRitual.Outcome.ANVIL_TOO_LOW, BindingRitual.check(true, AnvilTiers.ARCANE, 0, 30, true, true));
        assertEquals(BindingRitual.Outcome.MAX_BINDINGS, BindingRitual.check(true, d, 3, 30, true, true));
        assertEquals(BindingRitual.Outcome.NOT_ENOUGH_XP, BindingRitual.check(true, d, 0, 29, true, true));
        assertEquals(BindingRitual.Outcome.NO_REALM_GEM, BindingRitual.check(true, d, 0, 30, false, true));
        assertEquals(BindingRitual.Outcome.NO_BOUND_SPIRIT, BindingRitual.check(true, d, 0, 30, true, false));
    }

    @Test void threeBindingsAreAllowedAndTheFourthIsNot() {
        int d = AnvilTiers.PRIMORDIAL;
        assertEquals(BindingRitual.Outcome.OK, BindingRitual.check(true, d, 2, 60, true, true));
        assertEquals(BindingRitual.Outcome.MAX_BINDINGS, BindingRitual.check(true, d, 3, 60, true, true));
    }

    @Test void ceilingsStillApplyAfterBinding() {
        int capped = BindingRitual.boundLevel("sharpness", 30, 5, AnvilTiers.DRACONIC);
        assertEquals(AnvilTiers.cap("sharpness", 5, AnvilTiers.DRACONIC), capped);
        assertTrue(capped < 30);
        assertEquals(3, BindingRitual.boundLevel("sharpness", 3, 5, AnvilTiers.DRACONIC));
    }
}
