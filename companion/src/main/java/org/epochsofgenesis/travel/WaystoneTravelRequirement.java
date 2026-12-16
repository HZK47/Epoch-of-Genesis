package org.epochsofgenesis.travel;

import java.util.List;
import net.blay09.mods.waystones.api.requirement.WarpRequirement;
import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.entity.player.Player;
import net.neoforged.neoforge.energy.IEnergyStorage;

/**
 * Waystone jump price (TRV-002, TRV-003): XP by distance, FE drawn from the Waystone Capacitor under
 * the origin waystone, and a per-player cooldown, wrapped around whatever requirement Waystones
 * already built so its own rules still apply. Cross-dimension jumps are refused before Era III.
 */
public final class WaystoneTravelRequirement implements WarpRequirement {
    /** Persistent-data key holding the game tick at which the player may jump again. */
    public static final String READY_KEY = "cdg_waystone_ready_at";

    private final boolean eraLocked;
    private final long feCost;
    private final IEnergyStorage capacitor;
    private final int xpPoints;
    private final long cooldownTicks;
    private final WarpRequirement inner;
    private long previousReadyAt;
    private int drawn;

    /**
     * @param feCost    FE the jump draws from {@code capacitor}; 0 means no FE is needed
     * @param capacitor the capacitor under the origin waystone, or null when there is none (a jump that
     *                  needs FE is then refused: AD-012)
     */
    public WaystoneTravelRequirement(int xpPoints, long cooldownTicks, long feCost, IEnergyStorage capacitor,
            boolean eraLocked, WarpRequirement inner) {
        this.eraLocked = eraLocked;
        this.feCost = feCost;
        this.capacitor = capacitor;
        this.xpPoints = xpPoints;
        this.cooldownTicks = cooldownTicks;
        this.inner = inner;
    }

    @Override
    public boolean canAfford(Player player) {
        return !eraLocked
                && (inner == null || inner.canAfford(player))
                && !onCooldown(player)
                && player.totalExperience >= xpPoints
                && (feCost <= 0L || (capacitor != null && capacitor.getEnergyStored() >= feCost));
    }

    @Override
    public void consume(Player player) {
        if (inner != null) {
            inner.consume(player);
        }
        if (feCost > 0L && capacitor != null) {
            drawn = capacitor.extractEnergy((int) Math.min(feCost, Integer.MAX_VALUE), false);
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
        if (drawn > 0 && capacitor != null) {
            capacitor.receiveEnergy(drawn, false);
            drawn = 0;
        }
    }

    @Override
    public void appendHoverText(Player player, List<Component> tooltip) {
        if (inner != null) {
            inner.appendHoverText(player, tooltip);
        }
        if (eraLocked) {
            tooltip.add(Component.translatable("cdg.waystone.era_locked"));
        }
        if (xpPoints > 0) {
            tooltip.add(Component.translatable("cdg.waystone.xp_cost", xpPoints));
        }
        if (feCost > 0L) {
            tooltip.add(Component.translatable(capacitor == null ? "cdg.waystone.no_capacitor" : "cdg.waystone.fe_cost", feCost));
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
        return !eraLocked && xpPoints <= 0 && cooldownTicks <= 0 && feCost <= 0L && (inner == null || inner.isEmpty());
    }

    private static boolean onCooldown(Player player) {
        return player instanceof ServerPlayer
                && player.level().getGameTime() < player.getPersistentData().getLong(READY_KEY);
    }
}
