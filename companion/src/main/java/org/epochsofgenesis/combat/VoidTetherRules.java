package org.epochsofgenesis.combat;

/**
 * Void Tether trigger rules (GAD-006): a void fall always triggers; dropping below 15% health triggers only
 * outside combat (no combat damage in the last 15 s, and the hit itself is not combat damage); a 5-minute
 * cooldown covers both because the tether counts as a teleport.
 */
public final class VoidTetherRules {
    public static final long COOLDOWN_TICKS = 5L * 60L * 20L;
    public static final long COMBAT_WINDOW_TICKS = 15L * 20L;
    public static final double LOW_HEALTH_FRACTION = 0.15D;

    public enum Trigger { NONE, VOID, LOW_HEALTH }

    private VoidTetherRules() {}

    /**
     * @param lastCombatTick tick of the last combat damage before this hit, or a very negative number if none
     * @param lastUseTick    tick of the last tether use, or a very negative number if none
     */
    public static Trigger decide(boolean voidDamage, boolean combatHit, double healthAfter, double maxHealth,
            long now, long lastCombatTick, long lastUseTick) {
        if (now - lastUseTick < COOLDOWN_TICKS) {
            return Trigger.NONE;
        }
        if (voidDamage) {
            return Trigger.VOID;
        }
        boolean low = healthAfter <= maxHealth * LOW_HEALTH_FRACTION;
        boolean quiet = !combatHit && now - lastCombatTick >= COMBAT_WINDOW_TICKS;
        return low && quiet ? Trigger.LOW_HEALTH : Trigger.NONE;
    }
}
