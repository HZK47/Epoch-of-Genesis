package org.epochsofgenesis.combat;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;

/**
 * Pure model of PVP-002: a player who logs out while combat-locked leaves a body in the world for
 * {@code bodySeconds}. If the body is killed it drops the player's items as normal; if it expires
 * the player's state is simply kept; if the player logs back in while it stands, the body is
 * removed and play resumes. Time is supplied in game ticks; state is in memory only and the
 * adapter is responsible for persisting the body entity itself.
 */
public final class CombatLogBodies {
    private static final int TICKS_PER_SECOND = 20;

    public enum LoginOutcome { NO_BODY, BODY_REMOVED, BODY_WAS_KILLED }

    public enum Fate { STANDING, KILLED }

    private record Body(long expiresTick, Fate fate) {}

    private final long bodyTicks;
    private final Map<UUID, Body> bodies = new HashMap<>();
    /** Players whose body was killed while offline; reported once on next login. */
    private final Map<UUID, Boolean> killedWhileOffline = new HashMap<>();

    public CombatLogBodies(int bodySeconds) {
        if (bodySeconds < 0) {
            throw new IllegalArgumentException("bodySeconds must be >= 0");
        }
        this.bodyTicks = (long) bodySeconds * TICKS_PER_SECOND;
    }

    /** @return true if a body must be spawned for this logout. */
    public boolean onLogout(UUID player, boolean combatLocked, long nowTick) {
        if (!combatLocked || bodyTicks == 0) {
            return false;
        }
        bodies.put(player, new Body(nowTick + bodyTicks, Fate.STANDING));
        return true;
    }

    public boolean hasStandingBody(UUID player, long nowTick) {
        Body b = bodies.get(player);
        return b != null && b.fate() == Fate.STANDING && nowTick < b.expiresTick();
    }

    /** @return true if the kill counts, so the adapter drops the stored items. */
    public boolean onBodyKilled(UUID player, long nowTick) {
        if (!hasStandingBody(player, nowTick)) {
            return false;
        }
        bodies.remove(player);
        killedWhileOffline.put(player, Boolean.TRUE);
        return true;
    }

    /** Removes expired bodies and returns the owners whose body must be despawned. */
    public List<UUID> expire(long nowTick) {
        List<UUID> expired = new ArrayList<>();
        bodies.entrySet().removeIf(e -> {
            if (nowTick >= e.getValue().expiresTick()) {
                expired.add(e.getKey());
                return true;
            }
            return false;
        });
        return expired;
    }

    public LoginOutcome onLogin(UUID player, long nowTick) {
        if (killedWhileOffline.remove(player) != null) {
            return LoginOutcome.BODY_WAS_KILLED;
        }
        Body b = bodies.remove(player);
        if (b == null) {
            return LoginOutcome.NO_BODY;
        }
        return nowTick < b.expiresTick() ? LoginOutcome.BODY_REMOVED : LoginOutcome.NO_BODY;
    }

    public int standingCount() {
        return bodies.size();
    }
}
