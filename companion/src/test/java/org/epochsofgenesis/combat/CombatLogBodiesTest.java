package org.epochsofgenesis.combat;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.List;
import java.util.UUID;
import org.epochsofgenesis.combat.CombatLogBodies.LoginOutcome;
import org.junit.jupiter.api.Test;

final class CombatLogBodiesTest {
    private final CombatLogBodies bodies = new CombatLogBodies(15);
    private final UUID p = UUID.randomUUID();

    @Test void unlockedLogoutLeavesNoBody() {
        assertFalse(bodies.onLogout(p, false, 0));
        assertEquals(0, bodies.standingCount());
    }

    @Test void lockedLogoutLeavesBodyForFifteenSeconds() {
        assertTrue(bodies.onLogout(p, true, 100));
        assertTrue(bodies.hasStandingBody(p, 100 + 299));
        assertFalse(bodies.hasStandingBody(p, 100 + 300));
    }

    @Test void killingStandingBodyCountsAndIsReportedOnLogin() {
        bodies.onLogout(p, true, 0);
        assertTrue(bodies.onBodyKilled(p, 10));
        assertFalse(bodies.onBodyKilled(p, 11));
        assertEquals(LoginOutcome.BODY_WAS_KILLED, bodies.onLogin(p, 50));
        assertEquals(LoginOutcome.NO_BODY, bodies.onLogin(p, 51));
    }

    @Test void killAfterExpiryDoesNotCount() {
        bodies.onLogout(p, true, 0);
        assertFalse(bodies.onBodyKilled(p, 300));
    }

    @Test void expiryReturnsOwnersOnce() {
        bodies.onLogout(p, true, 0);
        assertEquals(List.of(), bodies.expire(299));
        assertEquals(List.of(p), bodies.expire(300));
        assertEquals(List.of(), bodies.expire(301));
    }

    @Test void loginWhileBodyStandsRemovesIt() {
        bodies.onLogout(p, true, 0);
        assertEquals(LoginOutcome.BODY_REMOVED, bodies.onLogin(p, 100));
        assertEquals(0, bodies.standingCount());
    }

    @Test void loginAfterExpiryIsPlain() {
        bodies.onLogout(p, true, 0);
        assertEquals(LoginOutcome.NO_BODY, bodies.onLogin(p, 400));
    }

    @Test void zeroSecondsDisablesFeatureAndNegativeRejected() {
        assertFalse(new CombatLogBodies(0).onLogout(p, true, 0));
        assertThrows(IllegalArgumentException.class, () -> new CombatLogBodies(-1));
    }
}
