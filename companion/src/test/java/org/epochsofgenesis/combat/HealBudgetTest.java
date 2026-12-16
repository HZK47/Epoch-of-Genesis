package org.epochsofgenesis.combat;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.UUID;
import org.junit.jupiter.api.Test;

final class HealBudgetTest {
    private final HealBudget budget = new HealBudget(new CombatCaps(CombatCaps.Config.DEFAULTS));
    private final UUID id = UUID.randomUUID();

    @Test void stackedHealsStopAtTwentyPercentPerSecond() {
        assertEquals(25D, budget.apply(id, 25D, 200D, 100));
        assertEquals(15D, budget.apply(id, 100D, 200D, 105));
        assertEquals(0D, budget.apply(id, 10D, 200D, 119));
    }

    @Test void budgetResetsAfterOneSecond() {
        budget.apply(id, 100D, 200D, 0);
        assertEquals(0D, budget.apply(id, 5D, 200D, 19));
        assertEquals(40D, budget.apply(id, 100D, 200D, 20));
    }

    @Test void backwardsClockStartsFreshWindow() {
        budget.apply(id, 100D, 200D, 1000);
        assertEquals(40D, budget.apply(id, 100D, 200D, 10));
    }

    @Test void forgetClearsBudget() {
        budget.apply(id, 100D, 200D, 0);
        budget.forget(id);
        assertEquals(40D, budget.apply(id, 100D, 200D, 1));
    }
}
