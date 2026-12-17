package org.epochsofgenesis.combat;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.UUID;
import org.epochsofgenesis.item.ProspectorDraught;
import org.epochsofgenesis.item.ProspectorDraught.Tier;
import org.junit.jupiter.api.Test;

final class AssistedAndDraughtTest {
    @Test void assistedScalesHealthDamageAndWarnings() {
        assertEquals(500.0D, AssistedMode.scaledBossHealth(1000.0D), 1e-9);
        assertEquals(60.0D, AssistedMode.scaledBossDamage(100.0D), 1e-9);
        assertEquals(30L, AssistedMode.scaledWarningTicks(20L));
    }

    @Test void sigilWindowIsThirtySecondsFromFightStart() {
        assertTrue(AssistedMode.sigilStillValid(100, 100));
        assertTrue(AssistedMode.sigilStillValid(100, 100 + 600));
        assertFalse(AssistedMode.sigilStillValid(100, 100 + 601));
        assertFalse(AssistedMode.sigilStillValid(100, 99));
    }

    @Test void assistedKeepsProgressionAndAuthenticVictoryButHalvesLootAndDropsTrophy() {
        AssistedMode.Rewards a = AssistedMode.rewards(true);
        assertTrue(a.progressionItem());
        assertTrue(a.authenticVictory());
        assertEquals(0.5D, a.lootRollMultiplier(), 1e-9);
        assertFalse(a.trophy());
        assertFalse(a.title());
        AssistedMode.Rewards n = AssistedMode.rewards(false);
        assertTrue(n.trophy() && n.title());
        assertEquals(1.0D, n.lootRollMultiplier(), 1e-9);
    }

    @Test void tiersMatchTheSpecTable() {
        assertEquals(24, Tier.COMMON.radiusBlocks);
        assertEquals(90, Tier.COMMON.durationSeconds);
        assertTrue(Tier.COMMON.reveals("tin"));
        assertEquals(5, Tier.EXOTIC.era);
        assertEquals(12, Tier.EXOTIC.radiusBlocks);
        assertEquals(30, Tier.EXOTIC.durationSeconds);
        assertEquals("dragon_scale", Tier.EXOTIC.reagent);
        assertFalse(Tier.RARE.reveals("iron"));
    }

    @Test void oneDraughtBlocksOthersForThreeMinutes() {
        ProspectorDraught d = new ProspectorDraught();
        UUID p = UUID.randomUUID();
        assertTrue(d.drink(p, 0));
        assertFalse(d.drink(p, 3599));
        assertTrue(d.drink(p, 3600));
    }

    @Test void nothingIsRevealedBeyondTheRadiusOrAfterExpiry() {
        assertTrue(ProspectorDraught.revealsAt(Tier.UNCOMMON, 20.0D, true));
        assertFalse(ProspectorDraught.revealsAt(Tier.UNCOMMON, 20.1D, true));
        assertFalse(ProspectorDraught.revealsAt(Tier.UNCOMMON, 1.0D, false));
    }

    @org.junit.jupiter.api.Test void assistedLootKeepsHalfRoundedDown() {
        org.junit.jupiter.api.Assertions.assertEquals(0, AssistedMode.lootCount(1));
        org.junit.jupiter.api.Assertions.assertEquals(1, AssistedMode.lootCount(3));
        org.junit.jupiter.api.Assertions.assertEquals(32, AssistedMode.lootCount(64));
    }
}
