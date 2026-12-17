package org.epochsofgenesis.combat;

import java.util.Map;

/**
 * Anvil enchantment ceilings by tier (ANV-001). Anvil (Era I) keeps vanilla maximums, Reinforced
 * (II) +2, Arcane (III) X, Draconic (V) XV, Primordial (VII) XX. Pure; only the vanilla anvil exists
 * so far. An enchantment can never go above its own registered maximum.
 */
public final class AnvilTiers {
    public static final int ANVIL = 1;
    public static final int REINFORCED = 2;
    public static final int ARCANE = 3;
    public static final int DRACONIC = 5;
    public static final int PRIMORDIAL = 7;

    /** Vanilla 1.21.1 maximum levels of the enchantments the pack raises (AD-009). */
    private static final Map<String, Integer> VANILLA_MAX = Map.ofEntries(
            Map.entry("bane_of_arthropods", 5), Map.entry("blast_protection", 4), Map.entry("breach", 4),
            Map.entry("density", 5), Map.entry("depth_strider", 3), Map.entry("efficiency", 5),
            Map.entry("feather_falling", 4), Map.entry("fire_aspect", 2), Map.entry("fire_protection", 4),
            Map.entry("fortune", 3), Map.entry("frost_walker", 2), Map.entry("impaling", 5),
            Map.entry("knockback", 2), Map.entry("looting", 3), Map.entry("loyalty", 3),
            Map.entry("luck_of_the_sea", 3), Map.entry("lure", 3), Map.entry("piercing", 4),
            Map.entry("power", 5), Map.entry("projectile_protection", 4), Map.entry("protection", 4),
            Map.entry("punch", 2), Map.entry("quick_charge", 3), Map.entry("respiration", 3),
            Map.entry("riptide", 3), Map.entry("sharpness", 5), Map.entry("smite", 5),
            Map.entry("soul_speed", 3), Map.entry("sweeping_edge", 3), Map.entry("swift_sneak", 3),
            Map.entry("thorns", 3), Map.entry("unbreaking", 3), Map.entry("wind_burst", 3));

    private AnvilTiers() {}

    /**
     * Highest level the given anvil tier may produce.
     *
     * @param path        enchantment path in the {@code minecraft} namespace (for example {@code sharpness})
     * @param registryMax the enchantment's registered maximum in this pack
     */
    public static int cap(String path, int registryMax, int tier) {
        Integer vanilla = VANILLA_MAX.get(path);
        if (vanilla == null) {
            return registryMax; // not raised by the pack: its own maximum applies at every tier
        }
        int tierCap = switch (tier) {
            case ANVIL -> vanilla;
            case REINFORCED -> vanilla + 2;
            case ARCANE -> 10;
            case DRACONIC -> 15;
            case PRIMORDIAL -> 20;
            default -> throw new IllegalArgumentException("unknown anvil tier " + tier);
        };
        return Math.min(registryMax, tierCap);
    }

    /** Menu class of the Enhanced Anvil block, which the pack renames the Draconic Anvil (ANV-001). */
    public static final String ENHANCED_ANVIL_MENU = "com.utteam.enhancedanvil.block.EnhancedAnvilMenu";

    /** Ceiling tier of the anvil whose menu class is {@code menuClassName}; anything else is the plain Anvil. */
    public static int tierForMenu(String menuClassName) {
        return ENHANCED_ANVIL_MENU.equals(menuClassName) ? DRACONIC : ANVIL;
    }

    /** The ceiling tier of the enchanting table in a world era (ENC-002): never above that era's anvil tier. */
    public static int tableTier(int era) {
        if (era <= 1) {
            return ANVIL;
        }
        return era == 2 ? REINFORCED : ARCANE;
    }

    /** Ceiling tier of generated loot in a world era (ENC-002): X to Era III, XV in Era IV, XX from Era V. */
    public static int lootTier(int era) {
        if (era <= 3) {
            return ARCANE;
        }
        return era == 4 ? DRACONIC : PRIMORDIAL;
    }

    /** Level an anvil gives when {@code incoming} is merged onto an item already holding {@code existing}. */
    public static int merged(int existing, int incoming) {
        if (existing == incoming) {
            return existing + 1;
        }
        return Math.max(existing, incoming);
    }
}
