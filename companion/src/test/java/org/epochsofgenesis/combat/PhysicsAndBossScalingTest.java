package org.epochsofgenesis.combat;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.epochsofgenesis.combat.BossScaling.Config;
import org.junit.jupiter.api.Test;

final class PhysicsAndBossScalingTest {
    @Test void oneJouleIsTwoAndAHalfFe() {
        assertEquals(2.5D, PhysicsScale.joulesToFe(1.0D), 1e-12);
        assertEquals(1.0D, PhysicsScale.feToJoules(2.5D), 1e-12);
        assertEquals(1_000_000.0D, PhysicsScale.feToJoules(PhysicsScale.joulesToFe(1_000_000.0D)), 1e-6);
    }

    @Test void wholeFeRoundsAndClamps() {
        assertEquals(3L, PhysicsScale.wholeFe(1.0D));   // 2.5 rounds half up
        assertEquals(0L, PhysicsScale.wholeFe(-5.0D));
    }

    @Test void healthGrowsWithPlayersButNotPerCapita() {
        BossScaling s = new BossScaling(Config.DEFAULTS);
        assertEquals(1.0D, s.healthMultiplier(1), 1e-12);
        assertEquals(1.5D, s.healthMultiplier(2), 1e-12);
        assertEquals(2.5D, s.healthMultiplier(4), 1e-12);
        double solo = s.healthPerPlayer(1000, 1);
        for (int n = 2; n <= 8; n++) {
            assertTrue(s.healthPerPlayer(1000, n) <= solo, "per-player load must not exceed solo at " + n);
        }
    }

    @Test void playerCountIsClampedBothWays() {
        BossScaling s = new BossScaling(Config.DEFAULTS);
        assertEquals(1.0D, s.healthMultiplier(0), 1e-12);
        assertEquals(s.healthMultiplier(8), s.healthMultiplier(50), 1e-12);
    }

    @Test void badConfigRejected() {
        assertThrows(IllegalArgumentException.class, () -> new Config(-0.1, 4));
        assertThrows(IllegalArgumentException.class, () -> new Config(0.5, 0));
    }
}
