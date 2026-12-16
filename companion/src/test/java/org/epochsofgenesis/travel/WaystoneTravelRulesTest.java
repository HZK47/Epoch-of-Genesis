package org.epochsofgenesis.travel;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.epochsofgenesis.travel.WaystoneTravelRules.Config;
import org.epochsofgenesis.travel.WaystoneTravelRules.Cost;
import org.epochsofgenesis.travel.WaystoneTravelRules.Refusal;
import org.junit.jupiter.api.Test;

final class WaystoneTravelRulesTest {
    private final WaystoneTravelRules rules = new WaystoneTravelRules(Config.DEFAULTS);

    @Test void specExampleThousandBlocksCosts2000FeAnd130sCooldown() {
        Cost c = rules.price(1000, false);
        assertEquals(2000L, c.feCost());
        assertEquals(130, c.cooldownSeconds());
        assertEquals(50, c.xpPoints());
    }

    @Test void jumpWithinFreeRadiusHasNoCooldown() {
        assertEquals(0, rules.price(100, false).cooldownSeconds());
        assertEquals(0, rules.price(0, false).cooldownSeconds());
    }

    @Test void crossDimensionAddsPenalty() {
        assertEquals(130 + 60, rules.price(1000, true).cooldownSeconds());
        assertEquals(60, rules.price(10, true).cooldownSeconds());
    }

    @Test void interdimensionalRefusedBeforeEraThree() {
        Cost c = rules.price(500, true);
        assertEquals(Refusal.INTERDIMENSIONAL_LOCKED, rules.check(c, Long.MAX_VALUE, true, false));
        assertEquals(Refusal.NONE, rules.check(c, Long.MAX_VALUE, true, true));
    }

    @Test void dryOrShortCapacitorRefusesWarp() {
        Cost c = rules.price(1000, false);
        assertEquals(Refusal.CAPACITOR_EMPTY, rules.check(c, 0, false, false));
        assertEquals(Refusal.CAPACITOR_EMPTY, rules.check(c, 1999, false, false));
        assertEquals(Refusal.NONE, rules.check(c, 2000, false, false));
    }

    @Test void invalidInputsAreRejected() {
        assertThrows(IllegalArgumentException.class, () -> rules.price(-1, false));
        assertThrows(IllegalArgumentException.class, () -> rules.price(Double.NaN, false));
        assertThrows(IllegalArgumentException.class, () -> new Config(30, 1, 100, 60, -1, 0.05, 1));
        assertThrows(IllegalArgumentException.class, () -> new Config(30, 1, 100, 60, 2, Double.NaN, 1));
    }
}
