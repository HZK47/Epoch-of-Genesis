package org.epochsofgenesis.travel;

import net.blay09.mods.balm.api.Balm;
import net.blay09.mods.waystones.api.Waystone;
import net.blay09.mods.waystones.api.event.WaystoneTeleportEvent;
import net.minecraft.core.BlockPos;
import net.minecraft.server.level.ServerPlayer;
import org.epochsofgenesis.config.CdgServerConfig;

/**
 * Connects Waystones to the pure travel rules (TRV-002, TRV-007 for Waystones). Loaded only when
 * Waystones is present, so this class and its imports never touch a pack without it.
 */
public final class WaystonesAdapter {
    private WaystonesAdapter() {}

    public static void register() {
        Balm.getEvents().onEvent(WaystoneTeleportEvent.Pre.class, WaystonesAdapter::onPre);
    }

    /** Wraps the requirement of every player jump with the pack's XP and cooldown price. */
    static void onPre(WaystoneTeleportEvent.Pre event) {
        if (!(event.getContext().getEntity() instanceof ServerPlayer player)) {
            return;
        }
        Waystone target = event.getContext().getTargetWaystone();
        if (target == null) {
            return;
        }
        WaystoneTravelRules.Cost cost = new WaystoneTravelRules(CdgServerConfig.get().waystoneConfig())
                .price(horizontalDistance(player, target.getPos()), event.getContext().isDimensionalTeleport());
        event.setRequirements(new WaystoneTravelRequirement(
                cost.xpPoints(), cost.cooldownSeconds() * 20L, event.getRequirements()));
    }

    private static double horizontalDistance(ServerPlayer player, BlockPos target) {
        double dx = player.getX() - target.getX();
        double dz = player.getZ() - target.getZ();
        return Math.sqrt(dx * dx + dz * dz);
    }
}
