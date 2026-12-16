package org.epochsofgenesis.gear;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.epochsofgenesis.gear.ProficiencyRules.Family;
import org.junit.jupiter.api.Test;

class ProficiencyRulesTest {
    @Test
    void bonusesScalePerLevelAndStopAtFifty() {
        assertEquals(0.25, ProficiencyRules.damageBonus(50), 1e-9);
        assertEquals(0.15, ProficiencyRules.attackSpeedBonus(50), 1e-9);
        assertEquals(-0.25, ProficiencyRules.cooldownChange(50), 1e-9);
        assertEquals(0.25, ProficiencyRules.damageBonus(80), 1e-9);
        assertEquals(0.0, ProficiencyRules.damageBonus(-3), 1e-9);
    }

    @Test
    void unlocksFollowTheSpecThresholds() {
        assertFalse(ProficiencyRules.unlocked(Family.SWORD, 19));
        assertTrue(ProficiencyRules.unlocked(Family.SWORD, 20));
        assertTrue(ProficiencyRules.unlocked(Family.MACE, 30));
        assertFalse(ProficiencyRules.unlocked(Family.DAGGER, 39));
        assertTrue(ProficiencyRules.unlocked(Family.DAGGER, 40));
        assertFalse(ProficiencyRules.unlocked(Family.BOW, 50)); // no unlock specified (Q-011)
    }

    @Test
    void trainingDummiesStopAtTen() {
        assertEquals(10, ProficiencyRules.ceilingFor(false));
        assertEquals(50, ProficiencyRules.ceilingFor(true));
    }

    @Test
    void levelsFollowTheDefaultXpCurve() {
        assertEquals(0, ProficiencyRules.levelForXp(24));
        assertEquals(1, ProficiencyRules.levelForXp(25));
        assertEquals(50, ProficiencyRules.levelForXp(31_875));
        assertEquals(50, ProficiencyRules.levelForXp(1_000_000));
        for (int level = 0; level <= 50; level++) {
            assertEquals(level, ProficiencyRules.levelForXp(ProficiencyRules.xpForLevel(level)));
        }
    }

    @Test
    void dummiesNeverGiveMoreThanLevelTen() {
        long cap = ProficiencyRules.xpForLevel(10);
        assertEquals(cap, ProficiencyRules.gain(cap - 1, 50, false));
        assertEquals(cap, ProficiencyRules.gain(cap, 5, false));
        assertEquals(cap + 5, ProficiencyRules.gain(cap, 5, true));
        assertEquals(ProficiencyRules.xpForLevel(50), ProficiencyRules.gain(ProficiencyRules.xpForLevel(50) - 1, 9, true));
    }
}
