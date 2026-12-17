package org.epochsofgenesis.travel;

import net.blay09.mods.balm.api.Balm;
import net.blay09.mods.waystones.api.Waystone;
import net.blay09.mods.waystones.api.event.BuildWaystoneSelectionMenuEvent;
import net.blay09.mods.waystones.api.event.WaystoneTeleportEvent;
import net.minecraft.core.BlockPos;
import net.minecraft.server.level.ServerPlayer;
import net.neoforged.neoforge.capabilities.Capabilities;
import net.neoforged.neoforge.energy.IEnergyStorage;
import org.epochsofgenesis.config.CdgServerConfig;
import org.epochsofgenesis.progression.EraData;
import org.epochsofgenesis.progression.EraRules;

/**
 * Connects Waystones to the pure travel rules (TRV-002, TRV-007 for Waystones). Loaded only when
 * Waystones is present, so this class and its imports never touch a pack without it.
 */
public final class WaystonesAdapter {
    private WaystonesAdapter() {}

    public static void register() {
        Balm.getEvents().onEvent(WaystoneTeleportEvent.Pre.class, WaystonesAdapter::onPre);
        Balm.getEvents().onEvent(BuildWaystoneSelectionMenuEvent.class, WaystonesAdapter::onBuildMenu);
    }

    /** Hides waystones in realms the player has not yet reached on foot (TRV-008). */
    public static void onBuildMenu(BuildWaystoneSelectionMenuEvent event) {
        var player = event.getPlayer();
        event.getWaystones().removeIf(waystone -> {
            var dimension = waystone.getDimension();
            return dimension != null && RealmDiscoveryData.isRealm(dimension.location())
                    && !RealmDiscoveryData.hasVisited(player, dimension.location());
        });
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
        IEnergyStorage capacitor = capacitorUnderOrigin(player, event.getContext());
        // A jump that starts at a waystone needs a capacitor beneath it (AD-012); jumps with no origin
        // waystone (warp items used in the field) are not charged FE here.
        boolean needsCapacitor = event.getContext().getFromWaystone().isPresent();
        boolean eraLocked = event.getContext().isDimensionalTeleport()
                && !EraRules.reached(EraData.get(player.server).era(), EraRules.DIMENSIONAL_TRAVEL_ERA);
        RealmDiscoveryData.markTeleport(player, player.level().getGameTime(), RealmDiscoveryData.TELEPORT_WINDOW_TICKS);
        net.blay09.mods.waystones.api.requirement.WarpRequirement priced = new WaystoneTravelRequirement(
                cost.xpPoints(), cost.cooldownSeconds() * 20L, needsCapacitor ? cost.feCost() : 0L, capacitor,
                eraLocked, event.getRequirements());
        var dimension = target.getDimension();
        event.setRequirements(dimension == null ? priced : new DiscoveryRequirement(dimension.location(), priced));
    }

    private static IEnergyStorage capacitorUnderOrigin(ServerPlayer player,
            net.blay09.mods.waystones.api.WaystoneTeleportContext context) {
        return context.getFromWaystone()
                .map(origin -> player.serverLevel().getCapability(Capabilities.EnergyStorage.BLOCK,
                        origin.getPos().below(), null))
                .orElse(null);
    }

    private static double horizontalDistance(ServerPlayer player, BlockPos target) {
        double dx = player.getX() - target.getX();
        double dz = player.getZ() - target.getZ();
        return Math.sqrt(dx * dx + dz * dz);
    }
}
