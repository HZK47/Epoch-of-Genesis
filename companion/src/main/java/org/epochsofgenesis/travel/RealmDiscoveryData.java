package org.epochsofgenesis.travel;

import java.util.HashSet;
import java.util.Set;
import net.minecraft.nbt.ListTag;
import net.minecraft.nbt.StringTag;
import net.minecraft.nbt.Tag;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.world.entity.player.Player;

/**
 * Player-data side of realm discovery (TRV-008): a realm is any dimension outside the {@code minecraft}
 * namespace (an agent default, AD-036). Visited realms are stored on the player; arrivals shortly after a
 * waystone or rift jump do not count as on foot. The rule itself lives in {@link RealmDiscovery}.
 */
public final class RealmDiscoveryData {
    public static final String VISITED_KEY = "cdg_realms_visited";
    public static final String TELEPORT_UNTIL_KEY = "cdg_teleport_until";
    /** Arrivals within this many ticks of a waystone or rift jump are treated as teleports. */
    public static final long TELEPORT_WINDOW_TICKS = 100L;

    private RealmDiscoveryData() {}

    public static boolean isRealm(ResourceLocation dimension) {
        return !"minecraft".equals(dimension.getNamespace());
    }

    public static Set<String> visited(Player player) {
        Set<String> out = new HashSet<>();
        for (Tag tag : player.getPersistentData().getList(VISITED_KEY, Tag.TAG_STRING)) {
            out.add(tag.getAsString());
        }
        return out;
    }

    public static boolean hasVisited(Player player, ResourceLocation dimension) {
        return !isRealm(dimension) || visited(player).contains(dimension.toString());
    }

    /** Marks the player as teleporting for the next {@link #TELEPORT_WINDOW_TICKS} ticks. */
    public static void markTeleport(Player player, long nowTick, long windowTicks) {
        player.getPersistentData().putLong(TELEPORT_UNTIL_KEY, nowTick + windowTicks);
    }

    public static boolean onFoot(Player player, long nowTick) {
        return nowTick > player.getPersistentData().getLong(TELEPORT_UNTIL_KEY);
    }

    /** Records an arrival; @return true if the realm was newly unlocked. */
    public static boolean onArrival(Player player, ResourceLocation dimension, long nowTick) {
        RealmDiscovery rules = new RealmDiscovery();
        rules.load(player.getUUID(), visited(player));
        if (!isRealm(dimension) || !rules.onEnterRealm(player.getUUID(), dimension.toString(), onFoot(player, nowTick))) {
            return false;
        }
        ListTag list = new ListTag();
        for (String realm : rules.saved(player.getUUID())) {
            list.add(StringTag.valueOf(realm));
        }
        player.getPersistentData().put(VISITED_KEY, list);
        return true;
    }
}
