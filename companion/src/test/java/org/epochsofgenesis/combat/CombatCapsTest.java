package org.epochsofgenesis.combat;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.epochsofgenesis.combat.CombatCaps.CeilingTier;
import org.epochsofgenesis.combat.CombatCaps.Config;
import org.junit.jupiter.api.Test;

final class CombatCapsTest {
    private final CombatCaps caps = new CombatCaps(Config.DEFAULTS);

    @Test void damageClampedAtTenMillion() {
        assertEquals(10_000_000D, caps.clampDamage(20_000_000D));
        assertEquals(5D, caps.clampDamage(5D));
        assertEquals(0D, caps.clampDamage(Double.NaN));
        assertEquals(0D, caps.clampDamage(-3D));
    }

    @Test void protectionStopsAtFiftyPercent() {
        assertEquals(0.50D, caps.clampProtection(0.80D));
        assertEquals(0.30D, caps.clampProtection(0.30D));
    }

    @Test void armourCeilingRisesOnlyWithTier() {
        assertEquals(0.60D, caps.clampArmour(0.95D, 0.50D, CeilingTier.BASE), 1e-9);
        assertEquals(0.75D, caps.clampArmour(0.95D, 0.50D, CeilingTier.REALM_DRAGON), 1e-9);
        assertEquals(0.90D, caps.clampArmour(0.99D, 0.50D, CeilingTier.PRIMORDIAL_DRAGON), 1e-9);
        // Combination is multiplicative and below the ceiling stays untouched: 1-(0.8*0.8)=0.36
        assertEquals(0.36D, caps.clampArmour(0.20D, 0.20D, CeilingTier.BASE), 1e-9);
    }

    @Test void nullifierLiftsNinetySixPercentBlockLimit() {
        assertEquals(0.96D, caps.clampBlock(0.99D, false));
        assertEquals(0.99D, caps.clampBlock(0.99D, true));
    }

    @Test void maxHealthClampedAt200() {
        assertEquals(200D, caps.clampMaxHealth(1_000D));
        assertEquals(20D, caps.clampMaxHealth(20D));
        assertEquals(1D, caps.clampMaxHealth(Double.NaN));
    }

    @Test void healingSharesTwentyPercentPerSecondBudget() {
        assertEquals(40D, caps.allowHeal(100D, 200D, 0D));
        assertEquals(15D, caps.allowHeal(100D, 200D, 25D));
        assertEquals(0D, caps.allowHeal(100D, 200D, 40D));
        assertEquals(0D, caps.allowHeal(100D, 200D, 90D));
        assertEquals(0D, caps.allowHeal(-5D, 200D, 0D));
    }

    @Test void armourStageStopsAtCeilingOfOriginalDamage() {
        // original 100: BASE ceiling 60% leaves at least 40. Armour wants to remove 80 of 100.
        assertEquals(60D, caps.capArmourReduction(80D, 100D, 100D, CeilingTier.BASE), 1e-9);
        assertEquals(75D, caps.capArmourReduction(80D, 100D, 100D, CeilingTier.REALM_DRAGON), 1e-9);
        assertEquals(30D, caps.capArmourReduction(30D, 100D, 100D, CeilingTier.BASE), 1e-9);
        assertEquals(0D, caps.capArmourReduction(10D, 40D, 100D, CeilingTier.BASE), 1e-9);
        assertEquals(0D, caps.capArmourReduction(-5D, 100D, 100D, CeilingTier.BASE), 1e-9);
    }

    @Test void enchantmentStageCapsProtectionAndCeiling() {
        // 100 enters the stage, Protection asks 80: capped at 50% = 50 (ceiling allows 60).
        assertEquals(50D, caps.capEnchantmentReduction(80D, 100D, 100D, CeilingTier.BASE), 1e-9);
        // armour already took 40 of 100: 60 enters, floor is 40, headroom 20 < 50% of 60.
        assertEquals(20D, caps.capEnchantmentReduction(50D, 60D, 100D, CeilingTier.BASE), 1e-9);
        // already at the floor: nothing more may be removed.
        assertEquals(0D, caps.capEnchantmentReduction(50D, 40D, 100D, CeilingTier.BASE), 1e-9);
        assertEquals(10D, caps.capEnchantmentReduction(10D, 100D, 100D, CeilingTier.PRIMORDIAL_DRAGON), 1e-9);
    }

    @Test void maxHealthExcessIsSubtractedAboveLimit() {
        assertEquals(0D, caps.maxHealthExcess(20D));
        assertEquals(0D, caps.maxHealthExcess(200D));
        assertEquals(300D, caps.maxHealthExcess(500D));
        assertEquals(0D, caps.maxHealthExcess(Double.NaN));
    }

    @Test void invalidConfigRejected() {
        assertThrows(IllegalArgumentException.class, () -> new Config(0, 0.5, 0.96, 200, 0.2));
        assertThrows(IllegalArgumentException.class, () -> new Config(1, 1.5, 0.96, 200, 0.2));
        assertThrows(IllegalArgumentException.class, () -> new Config(1, 0.5, 0.96, Double.NaN, 0.2));
    }
}
