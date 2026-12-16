package org.epochsofgenesis.combat;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.UUID;
import org.epochsofgenesis.combat.ArrivalShield.Action;
import org.epochsofgenesis.combat.ArrivalShield.Arrival;
import org.junit.jupiter.api.Test;

class ArrivalShieldTest {
    private static final UUID P = new UUID(0L, 1L);
    private final ArrivalShield shield = new ArrivalShield(ArrivalShield.Config.DEFAULTS);

    @Test
    void loginRaisesTheShieldForSixtySeconds() {
        assertTrue(shield.arrive(P, Arrival.LOGIN, 100));
        assertTrue(shield.isShielded(P, 100 + 1199));
        assertFalse(shield.isShielded(P, 100 + 1200));
    }

    @Test
    void eachListedActionLiftsTheShield() {
        for (Action action : new Action[] {Action.MOVE_KEY, Action.JUMP, Action.ATTACK, Action.USE_ITEM, Action.OPEN_CONTAINER}) {
            shield.arrive(P, Arrival.LOGIN, 0);
            assertTrue(shield.isShielded(P, 1), action.name());
            shield.onAction(P, action);
            assertFalse(shield.isShielded(P, 2), action.name());
        }
    }

    @Test
    void turningTheCameraDoesNotLiftIt() {
        shield.arrive(P, Arrival.RESPAWN, 0);
        shield.onAction(P, Action.CAMERA_TURN);
        assertTrue(shield.isShielded(P, 10));
    }

    @Test
    void respawnAndDimensionChangeAreSkippedRightAfterCombatDamage() {
        shield.recordCombatDamage(P, 1000);
        assertFalse(shield.arrive(P, Arrival.RESPAWN, 1000 + 299));
        assertFalse(shield.isShielded(P, 1000 + 300));
        assertFalse(shield.arrive(P, Arrival.DIMENSION_CHANGE, 1000 + 299));
        assertTrue(shield.arrive(P, Arrival.DIMENSION_CHANGE, 1000 + 300));
    }

    @Test
    void loginIsAlwaysShieldedEvenAfterCombatDamage() {
        shield.recordCombatDamage(P, 1000);
        assertTrue(shield.arrive(P, Arrival.LOGIN, 1001));
        assertTrue(shield.isShielded(P, 1002));
    }

    @Test
    void aSkippedArrivalClearsAnOlderShield() {
        shield.arrive(P, Arrival.LOGIN, 0);
        shield.recordCombatDamage(P, 5);
        assertFalse(shield.arrive(P, Arrival.DIMENSION_CHANGE, 10));
        assertFalse(shield.isShielded(P, 11));
    }

    @Test
    void forgetDropsAllState() {
        shield.arrive(P, Arrival.LOGIN, 0);
        shield.recordCombatDamage(P, 0);
        shield.forget(P);
        assertFalse(shield.isShielded(P, 1));
        assertTrue(shield.arrive(P, Arrival.RESPAWN, 2));
    }

    @Test
    void configIsValidated() {
        assertThrows(IllegalArgumentException.class, () -> new ArrivalShield.Config(-1, 0));
        assertThrows(IllegalArgumentException.class, () -> new ArrivalShield.Config(0, -1));
    }
}
