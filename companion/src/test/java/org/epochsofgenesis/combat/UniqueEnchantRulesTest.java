package org.epochsofgenesis.combat;

import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class UniqueEnchantRulesTest {
    @Test
    void resonantScalesWithLevelAndIgnoresNonsense() {
        assertEquals(0L, UniqueEnchantRules.resonantFe(0));
        assertEquals(60_000_000L, UniqueEnchantRules.resonantFe(3));
        assertEquals(100_000_000L, UniqueEnchantRules.resonantFe(5));
        assertEquals(100_000_000L, UniqueEnchantRules.resonantFe(99)); // capped at V
        assertEquals(0L, UniqueEnchantRules.resonantFe(-2));
    }

    @Test
    void phoenixBondAtLevelFiveRemovesAQuarterOfTheCooldown() {
        assertEquals(12_000L, UniqueEnchantRules.phoenixBondCooldown(12_000L, 0));
        assertEquals(9_000L, UniqueEnchantRules.phoenixBondCooldown(12_000L, 5));
        assertEquals(11_400L, UniqueEnchantRules.phoenixBondCooldown(12_000L, 1));
        assertEquals(9_000L, UniqueEnchantRules.phoenixBondCooldown(12_000L, 50)); // capped at V
    }
}
