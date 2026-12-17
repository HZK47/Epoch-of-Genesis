package org.epochsofgenesis.combat;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class AnvilTiersTest {
    @Test
    void theVanillaAnvilKeepsVanillaMaximums() {
        assertEquals(5, AnvilTiers.cap("sharpness", 20, AnvilTiers.ANVIL));
        assertEquals(3, AnvilTiers.cap("looting", 5, AnvilTiers.ANVIL));
        assertEquals(3, AnvilTiers.cap("unbreaking", 10, AnvilTiers.ANVIL));
    }

    @Test
    void higherTiersLiftTheCeilingButNeverPastTheRegisteredMaximum() {
        assertEquals(7, AnvilTiers.cap("sharpness", 20, AnvilTiers.REINFORCED));
        assertEquals(10, AnvilTiers.cap("sharpness", 20, AnvilTiers.ARCANE));
        assertEquals(15, AnvilTiers.cap("sharpness", 20, AnvilTiers.DRACONIC));
        assertEquals(20, AnvilTiers.cap("sharpness", 20, AnvilTiers.PRIMORDIAL));
        assertEquals(5, AnvilTiers.cap("looting", 5, AnvilTiers.PRIMORDIAL)); // registry max V
        assertEquals(6, AnvilTiers.cap("breach", 6, AnvilTiers.ARCANE));
    }

    @Test
    void enchantmentsThePackDoesNotRaiseKeepTheirOwnMaximum() {
        assertEquals(1, AnvilTiers.cap("mending", 1, AnvilTiers.ANVIL));
        assertEquals(5, AnvilTiers.cap("resonant", 5, AnvilTiers.ANVIL));
    }

    @Test
    void mergingMatchesVanillaRules() {
        assertEquals(4, AnvilTiers.merged(3, 3));
        assertEquals(5, AnvilTiers.merged(3, 5));
        assertEquals(5, AnvilTiers.merged(5, 2));
    }

    @Test
    void unknownTiersAreRejected() {
        assertThrows(IllegalArgumentException.class, () -> AnvilTiers.cap("sharpness", 20, 4));
    }

    @Test
    void theTableFollowsTheEraAnvilTier() {
        assertEquals(AnvilTiers.ANVIL, AnvilTiers.tableTier(1));
        assertEquals(AnvilTiers.REINFORCED, AnvilTiers.tableTier(2));
        assertEquals(AnvilTiers.ARCANE, AnvilTiers.tableTier(3));
        assertEquals(AnvilTiers.ARCANE, AnvilTiers.tableTier(8));
    }

    @Test
    void lootCeilingGrowsWithTheEra() {
        assertEquals(AnvilTiers.ARCANE, AnvilTiers.lootTier(1));
        assertEquals(AnvilTiers.ARCANE, AnvilTiers.lootTier(3));
        assertEquals(AnvilTiers.DRACONIC, AnvilTiers.lootTier(4));
        assertEquals(AnvilTiers.PRIMORDIAL, AnvilTiers.lootTier(5));
        assertEquals(AnvilTiers.PRIMORDIAL, AnvilTiers.lootTier(8));
    }

    @org.junit.jupiter.api.Test void enhancedAnvilMenuIsTheDraconicTier() {
        org.junit.jupiter.api.Assertions.assertEquals(AnvilTiers.DRACONIC,
                AnvilTiers.tierForMenu("com.utteam.enhancedanvil.block.EnhancedAnvilMenu"));
        org.junit.jupiter.api.Assertions.assertEquals(AnvilTiers.ANVIL,
                AnvilTiers.tierForMenu("net.minecraft.world.inventory.AnvilMenu"));
    }
}
