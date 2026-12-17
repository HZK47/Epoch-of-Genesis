package org.epochsofgenesis.item;

import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;

/**
 * Prospector's Draught tiers and the shared 3-minute lockout (DRA-001). Pure model: the adapter
 * that highlights blocks through stone is separate. Reagents are given as registry-style names.
 */
public final class ProspectorDraught {
    public static final int LOCKOUT_SECONDS = 180;

    public enum Tier {
        COMMON(1, List.of("coal", "copper", "iron", "tin"), 24, 90, "glow_berries"),
        UNCOMMON(2, List.of("gold", "redstone", "lapis", "lead", "silver"), 20, 60, "amethyst_shard"),
        RARE(3, List.of("diamond", "emerald", "osmium", "uranium"), 16, 45, "realm_reagent"),
        EXOTIC(5, List.of("draconium", "terminite", "realm_minerals"), 12, 30, "dragon_scale");

        public final int era;
        public final List<String> ores;
        public final int radiusBlocks;
        public final int durationSeconds;
        public final String reagent;

        Tier(int era, List<String> ores, int radiusBlocks, int durationSeconds, String reagent) {
            this.era = era;
            this.ores = ores;
            this.radiusBlocks = radiusBlocks;
            this.durationSeconds = durationSeconds;
            this.reagent = reagent;
        }

        public boolean reveals(String oreFamily) {
            return ores.contains(oreFamily);
        }
    }

    private final Map<UUID, Long> lockedUntilTick = new ConcurrentHashMap<>();

    /** One draught blocks every other draught for three minutes. */
    public boolean canDrink(UUID player, long nowTick) {
        return nowTick >= lockedUntilTick.getOrDefault(player, 0L);
    }

    /** @return true if the draught was consumed and the lockout started. */
    public boolean drink(UUID player, long nowTick) {
        if (!canDrink(player, nowTick)) {
            return false;
        }
        lockedUntilTick.put(player, nowTick + (long) LOCKOUT_SECONDS * 20L);
        return true;
    }

    /** Whether a block at {@code distanceBlocks} is revealed while the effect lasts (DRA-002: never beyond the radius). */
    public static boolean revealsAt(Tier tier, double distanceBlocks, boolean effectActive) {
        return effectActive && distanceBlocks >= 0 && distanceBlocks <= tier.radiusBlocks;
    }

    public void forget(UUID player) {
        lockedUntilTick.remove(player);
    }
}
