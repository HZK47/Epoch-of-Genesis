package org.epochsofgenesis.combat;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.UUID;
import org.epochsofgenesis.combat.JetpackHeat.Config;
import org.junit.jupiter.api.Test;

final class JetpackHeatTest {
    private final JetpackHeat heat = new JetpackHeat(Config.DEFAULTS);
    private final UUID p = UUID.randomUUID();

    private long flyInCombat(long from, long ticks) {
        long t = from;
        for (long i = 0; i < ticks; i++, t++) {
            heat.tick(p, true, true, t);
        }
        return t;
    }

    @Test void flightOutsideCombatNeverOverheats() {
        for (long t = 0; t < 5000; t++) {
            assertTrue(heat.tick(p, true, false, t));
        }
    }

    @Test void thirtySecondsOfCombatFlightOverheats() {
        long t = flyInCombat(0, 599);
        assertFalse(heat.isOverheated(p, t));
        assertFalse(heat.tick(p, true, true, t));
        assertTrue(heat.isOverheated(p, t + 1));
    }

    @Test void lockoutEndsAfterTenSeconds() {
        long t = flyInCombat(0, 600);
        long over = t - 1;
        assertTrue(heat.isOverheated(p, over + 199));
        assertFalse(heat.isOverheated(p, over + 200));
        assertTrue(heat.tick(p, false, true, over + 200));
    }

    @Test void restingCoolsHeatSoFlightResumesFresh() {
        long t = flyInCombat(0, 500);
        for (long i = 0; i < 250; i++, t++) {
            heat.tick(p, false, true, t);
        }
        t = flyInCombat(t, 500);
        assertFalse(heat.isOverheated(p, t));
    }

    @Test void forgetClearsStateAndBadConfigRejected() {
        long t = flyInCombat(0, 600);
        heat.forget(p);
        assertFalse(heat.isOverheated(p, t));
        assertThrows(IllegalArgumentException.class, () -> new Config(0, 1));
    }
}
