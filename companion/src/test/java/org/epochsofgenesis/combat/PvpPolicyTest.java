package org.epochsofgenesis.combat;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.epochsofgenesis.combat.PvpPolicy.Context;
import org.junit.jupiter.api.Test;

class PvpPolicyTest {
    @Test
    void flagMatrixHitLandsOnlyWhenBothHavePvpOn() {
        assertTrue(PvpPolicy.hitLands(Context.flagsOnly(true, true)));
        assertFalse(PvpPolicy.hitLands(Context.flagsOnly(true, false)));
        assertFalse(PvpPolicy.hitLands(Context.flagsOnly(false, true)));
        assertFalse(PvpPolicy.hitLands(Context.flagsOnly(false, false)));
    }

    @Test
    void teammatesNeverHurtEachOtherEvenInAnArena() {
        assertFalse(PvpPolicy.hitLands(new Context(true, true, true, false, false)));
        assertFalse(PvpPolicy.hitLands(new Context(true, true, true, false, true)));
    }

    @Test
    void anArenaSwitchesPvpOnForEveryoneInside() {
        assertTrue(PvpPolicy.hitLands(new Context(false, false, false, false, true)));
        // An arena that sits on claimed land still works.
        assertTrue(PvpPolicy.hitLands(new Context(false, false, false, true, true)));
    }

    @Test
    void claimedLandIsSafeEvenWhenBothOptedIn() {
        assertFalse(PvpPolicy.hitLands(new Context(true, true, false, true, false)));
    }

    @Test
    void everyCombinationFollowsThePriorityOrder() {
        for (int bits = 0; bits < 32; bits++) {
            Context c = new Context((bits & 1) != 0, (bits & 2) != 0, (bits & 4) != 0, (bits & 8) != 0, (bits & 16) != 0);
            boolean expected;
            if (c.sameTeam()) {
                expected = false;
            } else if (c.inArena()) {
                expected = true;
            } else if (c.inSafeClaim()) {
                expected = false;
            } else {
                expected = c.attackerOptedIn() && c.victimOptedIn();
            }
            assertEquals(expected, PvpPolicy.hitLands(c), "case " + bits);
        }
    }
}
