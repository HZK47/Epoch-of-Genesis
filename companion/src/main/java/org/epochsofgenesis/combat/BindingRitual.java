package org.epochsofgenesis.combat;

/**
 * Binding Ritual rules (ANV-002): joins otherwise incompatible enchantments on one item. It needs a
 * Draconic (Era V) or Primordial (Era VII) Anvil, an item the ritual has marked, one realm gem, 30 XP
 * levels and a bound spirit per binding, at most three bindings per item, and the anvil's enchantment
 * ceilings still apply. Pure model: the Occultism pentacle recipe, the item mark and the Enhanced Anvil
 * hook are adapters that do not exist yet.
 */
public final class BindingRitual {
    public static final int MAX_BINDINGS = 3;
    public static final int XP_LEVELS = 30;

    public enum Outcome { OK, ITEM_NOT_MARKED, ANVIL_TOO_LOW, MAX_BINDINGS, NOT_ENOUGH_XP, NO_REALM_GEM, NO_BOUND_SPIRIT }

    private BindingRitual() {}

    /** Whether an anvil of this tier (see {@link AnvilTiers}) may host the ritual. */
    public static boolean anvilAllowsRitual(int anvilTier) {
        return anvilTier >= AnvilTiers.DRACONIC;
    }

    public static Outcome check(boolean itemMarked, int anvilTier, int existingBindings, int xpLevels,
                                boolean hasRealmGem, boolean hasBoundSpirit) {
        if (!itemMarked) {
            return Outcome.ITEM_NOT_MARKED;
        }
        if (!anvilAllowsRitual(anvilTier)) {
            return Outcome.ANVIL_TOO_LOW;
        }
        if (existingBindings >= MAX_BINDINGS) {
            return Outcome.MAX_BINDINGS;
        }
        if (xpLevels < XP_LEVELS) {
            return Outcome.NOT_ENOUGH_XP;
        }
        if (!hasRealmGem) {
            return Outcome.NO_REALM_GEM;
        }
        return hasBoundSpirit ? Outcome.OK : Outcome.NO_BOUND_SPIRIT;
    }

    /** Level an enchantment may keep after a binding: the anvil tier's ceiling still applies. */
    public static int boundLevel(String path, int level, int registryMax, int anvilTier) {
        return Math.min(level, AnvilTiers.cap(path, registryMax, anvilTier));
    }
}
