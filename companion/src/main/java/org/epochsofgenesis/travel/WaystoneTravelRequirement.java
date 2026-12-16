package org.epochsofgenesis.travel;

import java.util.List;
import net.blay09.mods.waystones.api.requirement.WarpRequirement;
import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.entity.player.Player;

/**
 * Waystone jump price (TRV-002): XP by distance and a per-player cooldown, wrapped around whatever
 * requirement Waystones already built so its own rules still apply. The FE capacitor and the Era III
 * gate for cross-dimension jumps are not part of this class.
 */
public final class WaystoneTravelRequirement implements WarpRequirement {
    /** Persistent-data key holding the game tick at which the player may jump again. */
    public static final String READY_KEY = "cdg_waystone_ready_at";

    private final int xpPoints;
    private final long cooldownTicks;
    private final WarpRequirement inner;
    private long previousReadyAt;

    public WaystoneTravelRequirement(int xpPoints, long cooldownTicks, WarpRequirement inner) {
        this.xpPoints = xpPoints;
        this.cooldownTicks = cooldownTicks;
        this.inner = inner;
    }

    @Override
    public boolean canAfford(Player player) {
        return (inner == null || inner.canAfford(player))
                && !onCooldown(player)
                && player.totalExperience >= xpPoints;
    }

    @Override
    public void consume(Player player) {
        if (inner != null) {
            inner.consume(player);
        }
        previousReadyAt = player.getPersistentData().getLong(READY_KEY);
        if (xpPoints > 0) {
            player.giveExperiencePoints(-xpPoints);
        }
        if (cooldownTicks > 0) {
            player.getPersistentData().putLong(READY_KEY, player.level().getGameTime() + cooldownTicks);
        }
    }

    @Override
    public void rollback(Player player) {
        if (inner != null) {
            inner.rollback(player);
        }
        if (xpPoints > 0) {
            player.giveExperiencePoints(xpPoints);
        }
        player.getPersistentData().putLong(READY_KEY, previousReadyAt);
    }

    @Override
    public void appendHoverText(Player player, List<Component> tooltip) {
        if (inner != null) {
            inner.appendHoverText(player, tooltip);
        }
        if (xpPoints > 0) {
            tooltip.add(Component.translatable("cdg.waystone.xp_cost", xpPoints));
        }
        if (cooldownTicks > 0) {
            tooltip.add(Component.translatable("cdg.waystone.cooldown", cooldownTicks / 20L));
        }
        if (onCooldown(player)) {
            long left = (player.getPersistentData().getLong(READY_KEY) - player.level().getGameTime() + 19L) / 20L;
            tooltip.add(Component.translatable("cdg.waystone.on_cooldown", left));
        }
    }

    @Override
    public boolean isEmpty() {
        return xpPoints <= 0 && cooldownTicks <= 0 && (inner == null || inner.isEmpty());
    }

    private static boolean onCooldown(Player player) {
        return player instanceof ServerPlayer
                && player.level().getGameTime() < player.getPersistentData().getLong(READY_KEY);
    }
}
