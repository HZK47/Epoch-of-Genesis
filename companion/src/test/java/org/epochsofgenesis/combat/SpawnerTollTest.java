package org.epochsofgenesis.combat;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.List;
import org.junit.jupiter.api.Test;

class SpawnerTollTest {
    private static final class Tank implements SpawnerToll.Source {
        int fe;

        Tank(int fe) {
            this.fe = fe;
        }

        @Override
        public int extract(int want, boolean simulate) {
            int give = Math.min(want, fe);
            if (!simulate) {
                fe -= give;
            }
            return give;
        }
    }

    @Test
    void aSpawnerWithoutEnergyStops() {
        assertFalse(SpawnerToll.pay(List.of(), 1000));
        assertFalse(SpawnerToll.pay(List.of(new Tank(999)), 1000));
    }

    @Test
    void thePriceComesOutOfTheFirstSourceThatCanPayInFull() {
        Tank poor = new Tank(10);
        Tank rich = new Tank(5000);
        assertTrue(SpawnerToll.pay(List.of(poor, rich), 1000));
        assertEquals(10, poor.fe);
        assertEquals(4000, rich.fe);
    }

    @Test
    void aZeroPriceIsFree() {
        assertTrue(SpawnerToll.pay(List.of(), 0));
    }
}
