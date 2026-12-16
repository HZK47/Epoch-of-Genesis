package org.epochsofgenesis.gear;

/**
 * Weapon-family proficiency effects (PRF-001, PRF-002). Pure: per-level bonuses, unlock thresholds and
 * the training-dummy cap. How proficiency XP is earned is not specified yet and is not modelled.
 */
public final class ProficiencyRules {
    public static final int MAX_LEVEL = 50;
    public static final int DUMMY_CAP = 10;
    public static final double DAMAGE_PER_LEVEL = 0.005;
    public static final double ATTACK_SPEED_PER_LEVEL = 0.003;
    public static final double COOLDOWN_PER_LEVEL = -0.005;

    public enum Family { SWORD, AXE, DAGGER, SPEAR, MACE, BOW, CROSSBOW, SHIELD }

    public enum Unlock { SWORD_RIPOSTE, MACE_AIR_BRAKE, DAGGER_VANISH }

    /** Agent default AD-014: total XP to reach a level is 25 * level * (level + 1) / 2 (level 50 = 31,875). */
    public static long xpForLevel(int level) {
        int l = clamp(level);
        return 25L * l * (l + 1) / 2;
    }

    public static int levelForXp(long xp) {
        int level = 0;
        while (level < MAX_LEVEL && xp >= xpForLevel(level + 1)) {
            level++;
        }
        return level;
    }

    /** XP after a gain: never above what the ceiling level needs, never lowered. */
    public static long gain(long xp, long amount, boolean realOpponent) {
        long cap = xpForLevel(ceilingFor(realOpponent));
        return xp >= cap ? xp : Math.min(cap, xp + Math.max(0, amount));
    }

    private ProficiencyRules() {}

    public static int clamp(int level) {
        return Math.max(0, Math.min(MAX_LEVEL, level));
    }

    public static double damageBonus(int level) {
        return clamp(level) * DAMAGE_PER_LEVEL;
    }

    public static double attackSpeedBonus(int level) {
        return clamp(level) * ATTACK_SPEED_PER_LEVEL;
    }

    /** Ability cooldown change, negative (a reduction). */
    public static double cooldownChange(int level) {
        return clamp(level) * COOLDOWN_PER_LEVEL;
    }

    /** Level at which a family unlocks its ability, or -1 when it has none yet (Q-011). */
    public static int unlockLevel(Family family) {
        return switch (family) {
            case SWORD -> 20;
            case MACE -> 30;
            case DAGGER -> 40;
            default -> -1;
        };
    }

    public static boolean unlocked(Family family, int level) {
        int need = unlockLevel(family);
        return need >= 0 && clamp(level) >= need;
    }

    /** Highest level a kill or hit can raise proficiency to: training dummies stop at {@link #DUMMY_CAP}. */
    public static int ceilingFor(boolean realOpponent) {
        return realOpponent ? MAX_LEVEL : DUMMY_CAP;
    }
}
