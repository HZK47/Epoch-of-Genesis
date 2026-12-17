package org.epochsofgenesis.combat;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class GrappleMathTest {
    @Test void pullPointsAtTheAnchor() {
        double[] v = GrappleMath.pull(10.0D, 0.0D, 0.0D);
        assertEquals(GrappleMath.MAX_SPEED, v[0], 1e-9);
        assertEquals(0.0D, v[1], 1e-9);
    }

    @Test void speedIsClampedBetweenMinAndMax() {
        double[] near = GrappleMath.pull(0.5D, 0.0D, 0.0D);
        assertEquals(GrappleMath.MIN_SPEED, near[0], 1e-9);
        double[] far = GrappleMath.pull(0.0D, 100.0D, 0.0D);
        assertEquals(GrappleMath.MAX_SPEED, far[1], 1e-9);
        assertEquals(0.0D, far[0], 1e-9);
    }

    @Test void zeroOffsetGivesNoMotion() {
        assertEquals(0.0D, GrappleMath.pull(0.0D, 0.0D, 0.0D)[0]);
    }

    @Test void onlyTenHeartMobsAreLight() {
        assertTrue(GrappleMath.isLightMob(20.0D));
        assertFalse(GrappleMath.isLightMob(20.5D));
    }
}
