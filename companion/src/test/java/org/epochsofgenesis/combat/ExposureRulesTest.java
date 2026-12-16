package org.epochsofgenesis.combat;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class ExposureRulesTest {
    private final ExposureRules rules = new ExposureRules(ExposureRules.Config.DEFAULTS);

    @Test
    void glidingTargetsTakeTwentyFivePercentMoreFromProjectiles() {
        assertEquals(12.5D, rules.adjust(10.0D, true, true), 1e-9D);
    }

    @Test
    void otherCombinationsAreUnchanged() {
        assertEquals(10.0D, rules.adjust(10.0D, false, true), 1e-9D);
        assertEquals(10.0D, rules.adjust(10.0D, true, false), 1e-9D);
        assertEquals(10.0D, rules.adjust(10.0D, false, false), 1e-9D);
    }

    @Test
    void configIsValidated() {
        assertThrows(IllegalArgumentException.class, () -> new ExposureRules.Config(-0.1D));
        assertThrows(IllegalArgumentException.class, () -> new ExposureRules.Config(Double.NaN));
        assertThrows(IllegalArgumentException.class, () -> new ExposureRules.Config(11.0D));
    }
}
