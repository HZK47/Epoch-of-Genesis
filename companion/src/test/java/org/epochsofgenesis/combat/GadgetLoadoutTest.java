package org.epochsofgenesis.combat;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.epochsofgenesis.combat.GadgetLoadout.AddResult;
import org.epochsofgenesis.combat.GadgetLoadout.Gadget;
import org.epochsofgenesis.combat.GadgetLoadout.Kind;
import org.junit.jupiter.api.Test;

class GadgetLoadoutTest {
    private static Gadget defence(Kind kind, int tier) {
        return new Gadget(kind, tier, true);
    }

    @Test
    void fourthDefenceGadgetIsRefused() {
        GadgetLoadout belt = new GadgetLoadout(false);
        assertEquals(AddResult.ADDED, belt.tryAdd(defence(Kind.WARD, 1)));
        assertEquals(AddResult.ADDED, belt.tryAdd(defence(Kind.NULLIFIER, 1)));
        assertEquals(AddResult.ADDED, belt.tryAdd(defence(Kind.DAMPENER, 1)));
        assertEquals(AddResult.DEFENCE_LIMIT, belt.tryAdd(defence(Kind.THERMAL_VEIL, 1)));
        assertEquals(3, belt.defenceCount());
    }

    @Test
    void aNonDefenceGadgetStillFitsInTheFourthSlot() {
        GadgetLoadout belt = new GadgetLoadout(false);
        belt.tryAdd(defence(Kind.WARD, 1));
        belt.tryAdd(defence(Kind.NULLIFIER, 1));
        belt.tryAdd(defence(Kind.DAMPENER, 1));
        assertEquals(AddResult.ADDED, belt.tryAdd(new Gadget(Kind.OTHER, 1, false)));
        assertEquals(AddResult.BELT_FULL, belt.tryAdd(new Gadget(Kind.OTHER, 2, false)));
    }

    @Test
    void theArtificerHasFiveSlotsButTheSameDefenceLimit() {
        GadgetLoadout belt = new GadgetLoadout(true);
        for (int i = 0; i < 3; i++) {
            assertEquals(AddResult.ADDED, belt.tryAdd(defence(Kind.DAMPENER, i + 1)));
        }
        assertEquals(AddResult.DEFENCE_LIMIT, belt.tryAdd(defence(Kind.WARD, 1)));
        assertEquals(AddResult.ADDED, belt.tryAdd(new Gadget(Kind.OTHER, 1, false)));
        assertEquals(AddResult.ADDED, belt.tryAdd(new Gadget(Kind.OTHER, 1, false)));
        assertEquals(AddResult.BELT_FULL, belt.tryAdd(new Gadget(Kind.OTHER, 1, false)));
    }

    @Test
    void removingFreesASlot() {
        GadgetLoadout belt = new GadgetLoadout(false);
        Gadget ward = defence(Kind.WARD, 1);
        belt.tryAdd(ward);
        belt.tryAdd(defence(Kind.NULLIFIER, 1));
        belt.tryAdd(defence(Kind.DAMPENER, 1));
        assertTrue(belt.remove(ward));
        assertFalse(belt.remove(ward));
        assertEquals(AddResult.ADDED, belt.tryAdd(defence(Kind.THERMAL_VEIL, 1)));
    }

    @Test
    void twoNullifiersDoNotStackTheStrongestWorks() {
        GadgetLoadout belt = new GadgetLoadout(false);
        Gadget weak = defence(Kind.NULLIFIER, 1);
        Gadget strong = defence(Kind.NULLIFIER, 3);
        belt.tryAdd(weak);
        belt.tryAdd(strong);
        assertEquals(strong, belt.active(Kind.NULLIFIER, g -> true).orElseThrow());
    }

    @Test
    void theWeakerOneTakesOverOnlyWhileTheStrongerIsUnavailable() {
        GadgetLoadout belt = new GadgetLoadout(false);
        Gadget weak = defence(Kind.NULLIFIER, 1);
        Gadget strong = defence(Kind.NULLIFIER, 3);
        belt.tryAdd(weak);
        belt.tryAdd(strong);
        assertEquals(weak, belt.active(Kind.NULLIFIER, g -> g != strong).orElseThrow());
        assertEquals(strong, belt.active(Kind.NULLIFIER, g -> true).orElseThrow());
        assertTrue(belt.active(Kind.NULLIFIER, g -> false).isEmpty());
    }

    @Test
    void otherKindsAreIndependent() {
        GadgetLoadout belt = new GadgetLoadout(false);
        belt.tryAdd(defence(Kind.NULLIFIER, 2));
        belt.tryAdd(defence(Kind.DAMPENER, 1));
        assertEquals(Kind.DAMPENER, belt.active(Kind.DAMPENER, g -> true).orElseThrow().kind());
        assertTrue(belt.active(Kind.WARD, g -> true).isEmpty());
    }

    @Test
    void rejectsTierBelowOne() {
        assertThrows(IllegalArgumentException.class, () -> new Gadget(Kind.WARD, 0, true));
    }
}
