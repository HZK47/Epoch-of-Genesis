package org.epochsofgenesis.combat;

import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class HazardMeterTest {
    @Test void exposureFillsInTwentyFiveSeconds() {
        double meter = 0.0D;
        int seconds = 0;
        while (meter < HazardMeter.MAX) {
            meter = HazardMeter.next(meter, true, false);
            seconds++;
        }
        assertEquals(25, seconds);
        assertEquals(2.0D, HazardMeter.damage(meter));
    }

    @Test void safeSecondsDecayAndClampAtZero() {
        assertEquals(42.0D, HazardMeter.next(50.0D, false, false));
        assertEquals(0.0D, HazardMeter.next(5.0D, false, false));
    }

    @Test void aCountermeasureStopsTheRiseAndDrainsFaster() {
        assertEquals(60.0D, HazardMeter.next(80.0D, true, true));
        assertEquals(0.0D, HazardMeter.damage(HazardMeter.next(100.0D, true, true)));
    }

    @Test void gearCutsTheRiseButNotTheDecay() {
        assertEquals(52.0D, HazardMeter.next(50.0D, true, false, 0.5D));
        assertEquals(54.0D, HazardMeter.next(50.0D, true, false, 0.0D) - 0.0D);
        assertEquals(50.0D, HazardMeter.next(50.0D, true, false, 5.0D));
        assertEquals(42.0D, HazardMeter.next(50.0D, false, false, 0.5D));
    }
}
