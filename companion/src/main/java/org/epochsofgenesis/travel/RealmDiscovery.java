package org.epochsofgenesis.travel;

import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;
import java.util.UUID;

/**
 * Discovery-unlocked realm waystones (TRV-008): a realm's waystones link only after the player
 * has entered that realm on foot. Entering by any teleport does not count. In memory; the adapter
 * persists the sets in player data.
 */
public final class RealmDiscovery {
    private final Map<UUID, Set<String>> visited = new HashMap<>();

    /** Records an arrival; only an on-foot arrival unlocks the realm. @return true if newly unlocked. */
    public boolean onEnterRealm(UUID player, String realm, boolean onFoot) {
        return onFoot && visited.computeIfAbsent(player, k -> new HashSet<>()).add(realm);
    }

    public boolean canLink(UUID player, String realm) {
        return visited.getOrDefault(player, Set.of()).contains(realm);
    }

    /** Realms to list for this player; unvisited realms are hidden. */
    public Set<String> visibleRealms(UUID player, Set<String> allRealms) {
        Set<String> out = new HashSet<>(allRealms);
        out.retainAll(visited.getOrDefault(player, Set.of()));
        return out;
    }

    /** Restore saved discovery for a player (adapter load path). */
    public void load(UUID player, Set<String> realms) {
        visited.put(player, new HashSet<>(realms));
    }

    public Set<String> saved(UUID player) {
        return Set.copyOf(visited.getOrDefault(player, Set.of()));
    }

    public void forget(UUID player) {
        visited.remove(player);
    }
}
