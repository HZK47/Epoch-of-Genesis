package org.epochsofgenesis.travel;

import java.util.HashMap;
import java.util.Map;
import java.util.UUID;

/**
 * Pure Rift Anchor rules (TRV-005): one anchor per player, 1 GFE per jump from the player's shared
 * battery, and a 10-minute cooldown. Time is a caller-supplied game tick; FE is checked by the
 * caller against the battery and passed in. No NeoForge types.
 */
public final class RiftAnchorRules {
    /** @param feePerJump FE per jump (spec: 1 GFE); @param cooldownTicks spec: 10 minutes. */
    public record Config(long feePerJump, long cooldownTicks, int maxAnchorsPerPlayer) {
        public static final Config DEFAULTS = new Config(1_000_000_000L, 10L * 60L * 20L, 1);

        public Config {
            if (feePerJump < 0 || cooldownTicks < 0 || maxAnchorsPerPlayer < 1) {
                throw new IllegalArgumentException("invalid rift anchor config");
            }
        }
    }

    public enum Result { OK, SECOND_ANCHOR_REFUSED, ON_COOLDOWN, NOT_ENOUGH_FE, NO_ANCHOR }

    private final Config config;
    private final Map<UUID, Integer> anchors = new HashMap<>();
    private final Map<UUID, Long> readyAt = new HashMap<>();

    public RiftAnchorRules(Config config) {
        this.config = config;
    }

    public Result place(UUID player) {
        int count = anchors.getOrDefault(player, 0);
        if (count >= config.maxAnchorsPerPlayer()) {
            return Result.SECOND_ANCHOR_REFUSED;
        }
        anchors.put(player, count + 1);
        return Result.OK;
    }

    public void remove(UUID player) {
        anchors.computeIfPresent(player, (id, count) -> count > 1 ? count - 1 : null);
    }

    /** Attempts a jump; on {@link Result#OK} the cooldown starts and the caller draws {@link Config#feePerJump()}. */
    public Result jump(UUID player, long now, long batteryFe) {
        if (anchors.getOrDefault(player, 0) < 1) {
            return Result.NO_ANCHOR;
        }
        if (now < readyAt.getOrDefault(player, Long.MIN_VALUE)) {
            return Result.ON_COOLDOWN;
        }
        if (batteryFe < config.feePerJump()) {
            return Result.NOT_ENOUGH_FE;
        }
        readyAt.put(player, now + config.cooldownTicks());
        return Result.OK;
    }

    public long feePerJump() {
        return config.feePerJump();
    }
}
