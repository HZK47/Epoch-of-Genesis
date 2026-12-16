package org.epochsofgenesis.travel;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.UUID;
import org.epochsofgenesis.travel.CombatLock.Config;
import org.epochsofgenesis.travel.CombatLock.Verdict;
import org.junit.jupiter.api.Test;

final class CombatLockTest {
    private final CombatLock lock = new CombatLock(Config.DEFAULTS);
    private final UUID p = UUID.randomUUID();

    @Test void unlockedPlayerMayTeleportAnywhere() {
        assertEquals(Verdict.ALLOWED, lock.evaluate(p, 5000, true, 0));
    }

    @Test void lockBlocksLongTeleportsAndDimensionChangesFor15Seconds() {
        lock.onPlayerOrBossDamage(p, 100);
        assertEquals(Verdict.BLOCKED_COMBAT, lock.evaluate(p, 65, false, 101));
        assertEquals(Verdict.BLOCKED_COMBAT, lock.evaluate(p, 1, true, 101));
        assertEquals(Verdict.ALLOWED, lock.evaluate(p, 64, false, 101));
        assertEquals(Verdict.BLOCKED_COMBAT, lock.evaluate(p, 65, false, 100 + 299));
        assertEquals(Verdict.ALLOWED, lock.evaluate(p, 65, false, 100 + 300));
        assertFalse(lock.isLocked(p, 100 + 300));
    }

    @Test void newDamageExtendsButNeverShortensLock() {
        lock.onPlayerOrBossDamage(p, 0);
        lock.onPlayerOrBossDamage(p, 200);
        assertTrue(lock.isLocked(p, 499));
        assertFalse(lock.isLocked(p, 500));
    }

    @Test void mobilityBlinkHasSharedThreeSecondCooldown() {
        assertEquals(Verdict.ALLOWED, lock.evaluate(p, 8, false, 0));
        lock.commitMobility(p, 8, false, 0);
        assertEquals(Verdict.BLOCKED_MOBILITY_COOLDOWN, lock.evaluate(p, 3, false, 59));
        assertEquals(Verdict.ALLOWED, lock.evaluate(p, 3, false, 60));
        // Travel-class jump is not subject to the mobility cooldown.
        assertEquals(Verdict.ALLOWED, lock.evaluate(p, 30, false, 10));
    }

    @Test void forgetClearsState() {
        lock.onPlayerOrBossDamage(p, 0);
        lock.forget(p);
        assertFalse(lock.isLocked(p, 1));
    }

    @Test void invalidConfigRejected() {
        assertThrows(IllegalArgumentException.class, () -> new Config(-1, 64, 8, 3));
        assertThrows(IllegalArgumentException.class, () -> new Config(15, 4, 8, 3));
    }
}
