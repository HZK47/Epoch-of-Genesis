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

    @Test
    void anchoredGrowsWhileStillAndCapsAtTenSeconds() {
        assertEquals(0.0D, UniqueEnchantRules.anchoredResistance(5, 0), 1e-12);
        assertEquals(0.5D, UniqueEnchantRules.anchoredResistance(5, 5), 1e-12);
        assertEquals(1.0D, UniqueEnchantRules.anchoredResistance(5, 10), 1e-12);
        assertEquals(1.0D, UniqueEnchantRules.anchoredResistance(5, 600), 1e-12); // time cap
        assertEquals(0.2D, UniqueEnchantRules.anchoredResistance(1, 10), 1e-12);
        assertEquals(0.0D, UniqueEnchantRules.anchoredResistance(0, 10), 1e-12);
    }
}
