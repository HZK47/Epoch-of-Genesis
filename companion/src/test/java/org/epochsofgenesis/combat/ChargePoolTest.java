package org.epochsofgenesis.combat;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class ChargePoolTest {
    private static final long PERIOD = 600L;

    @Test void threeUsesThenEmpty() {
        ChargePool pool = ChargePool.full(3, PERIOD);
        pool = pool.spent(0L).spent(0L).spent(0L);
        assertEquals(0, pool.charges());
        assertFalse(pool.canSpend(1L));
        assertEquals(0, pool.spent(1L).charges());
    }

    @Test void oneChargeBackEveryThirtySeconds() {
        ChargePool pool = ChargePool.full(3, PERIOD).spent(0L).spent(0L).spent(0L);
        assertFalse(pool.canSpend(PERIOD - 1));
        assertTrue(pool.canSpend(PERIOD));
        assertEquals(2, pool.refilled(PERIOD * 2).charges());
        assertEquals(3, pool.refilled(PERIOD * 10).charges());
    }

    @Test void theClockOnlyRunsWhileBelowFull() {
        ChargePool pool = ChargePool.full(3, PERIOD);
        // Idle for a long time at full charge, then spend: the recharge starts from the spend, not from the past.
        pool = pool.spent(10_000L);
        assertEquals(2, pool.charges());
        assertEquals(2, pool.refilled(10_000L + PERIOD - 1).charges());
        assertEquals(3, pool.refilled(10_000L + PERIOD).charges());
    }
}
