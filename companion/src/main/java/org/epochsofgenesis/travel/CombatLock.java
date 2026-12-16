package org.epochsofgenesis.travel;

import java.util.Map;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;

/**
 * Pure combat-lock and mobility-cooldown model (TRV-006). Time is supplied by the caller in game
 * ticks so the logic is deterministic and free of NeoForge types. State is in memory only and is
 * intentionally not persisted: a lock lasts seconds and a restart clearing it is harmless.
 */
public final class CombatLock {
    private static final int TICKS_PER_SECOND = 20;

    /**
     * @param lockSeconds             lock duration after player/boss damage (spec: 15)
     * @param maxFreeTeleportBlocks   longest teleport still allowed while locked (spec: 64 blocks blocked beyond)
     * @param mobilityMaxBlocks       blinks up to this distance are mobility (spec: 8)
     * @param mobilityCooldownSeconds shared mobility cooldown (spec: 3)
     */
    public record Config(int lockSeconds, int maxFreeTeleportBlocks, int mobilityMaxBlocks,
                         int mobilityCooldownSeconds) {
        public static final Config DEFAULTS = new Config(15, 64, 8, 3);

        public Config {
            if (lockSeconds < 0 || maxFreeTeleportBlocks < 0 || mobilityMaxBlocks < 0
                    || mobilityCooldownSeconds < 0) {
                throw new IllegalArgumentException("combat lock values must be >= 0");
            }
            if (mobilityMaxBlocks > maxFreeTeleportBlocks) {
                throw new IllegalArgumentException("mobilityMaxBlocks must not exceed maxFreeTeleportBlocks");
            }
        }
    }

    public enum Verdict { ALLOWED, BLOCKED_COMBAT, BLOCKED_MOBILITY_COOLDOWN }

    private final Config config;
    private final Map<UUID, Long> lockedUntilTick = new ConcurrentHashMap<>();
    private final Map<UUID, Long> mobilityReadyTick = new ConcurrentHashMap<>();

    public CombatLock(Config config) {
        this.config = config;
    }

    /** Records damage from a player or boss; extends but never shortens an existing lock. */
    public void onPlayerOrBossDamage(UUID player, long nowTick) {
        long until = nowTick + (long) config.lockSeconds() * TICKS_PER_SECOND;
        lockedUntilTick.merge(player, until, Math::max);
    }

    public boolean isLocked(UUID player, long nowTick) {
        Long until = lockedUntilTick.get(player);
        if (until == null) {
            return false;
        }
        if (nowTick >= until) {
            lockedUntilTick.remove(player, until);
            return false;
        }
        return true;
    }

    /**
     * Evaluates a teleport. Does not consume the mobility cooldown; call {@link #commitMobility}
     * once the teleport actually happens.
     */
    public Verdict evaluate(UUID player, double distanceBlocks, boolean changesDimension, long nowTick) {
        if (isLocked(player, nowTick)
                && (changesDimension || distanceBlocks > config.maxFreeTeleportBlocks())) {
            return Verdict.BLOCKED_COMBAT;
        }
        if (!changesDimension && distanceBlocks <= config.mobilityMaxBlocks()
                && nowTick < mobilityReadyTick.getOrDefault(player, 0L)) {
            return Verdict.BLOCKED_MOBILITY_COOLDOWN;
        }
        return Verdict.ALLOWED;
    }

    public void commitMobility(UUID player, double distanceBlocks, boolean changesDimension, long nowTick) {
        if (!changesDimension && distanceBlocks <= config.mobilityMaxBlocks()) {
            mobilityReadyTick.put(player, nowTick + (long) config.mobilityCooldownSeconds() * TICKS_PER_SECOND);
        }
    }

    /** Drop state on logout so the maps stay bounded. */
    public void forget(UUID player) {
        lockedUntilTick.remove(player);
        mobilityReadyTick.remove(player);
    }
}
