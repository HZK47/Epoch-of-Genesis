package org.epochsofgenesis.combat;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class SpeedCapsTest {
    private final SpeedCaps caps = new SpeedCaps(SpeedCaps.Config.DEFAULTS);

    @Test
    void walkingIsCappedAtThreeTimesVanilla() {
        assertEquals(0.3D, caps.maxWalkSpeed(), 1e-12);
        assertEquals(0.0D, caps.walkExcess(0.13D), 1e-12);
        assertEquals(0.7D, caps.walkExcess(1.0D), 1e-12);
    }

    @Test
    void flyingIsCappedAtFourTimesVanilla() {
        assertEquals(0.2D, caps.maxFlySpeed(), 1e-12);
        assertEquals(0.05D, caps.clampFlySpeed(0.05D), 1e-12);
        assertEquals(0.2D, caps.clampFlySpeed(5.0D), 1e-12);
    }

    @Test
    void multipliersAreValidated() {
        assertThrows(IllegalArgumentException.class, () -> new SpeedCaps.Config(0.5D, 4.0D));
        assertThrows(IllegalArgumentException.class, () -> new SpeedCaps.Config(3.0D, Double.NaN));
    }
}
