package org.epochsofgenesis.events;

import net.minecraft.core.BlockPos;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.network.chat.Component;
import net.minecraft.resources.ResourceKey;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.level.Level;
import net.neoforged.bus.api.SubscribeEvent;
import net.neoforged.fml.common.EventBusSubscriber;
import net.neoforged.neoforge.event.entity.player.PlayerEvent;
import org.epochsofgenesis.block.ExpeditionBeaconRules;
import org.epochsofgenesis.bootstrap.CdgCore;

/**
 * Expedition Beacon respawn handling (ITM-001). Using a beacon sets the player's respawn point and
 * remembers it; after a death the player only returns there if the 30 minute cooldown has passed,
 * otherwise they come back at the world spawn.
 */
@EventBusSubscriber(modid = CdgCore.MOD_ID)
public final class ExpeditionBeaconEvents {
    public static final String BEACON_KEY = "cdg_beacon";
    private static final String LAST_KEY = "cdg_beacon_last";

    private ExpeditionBeaconEvents() {}

    /** Makes the beacon at {@code pos} the player's respawn point and remembers it as theirs. */
    public static void bind(ServerPlayer player, ResourceKey<Level> dimension, BlockPos pos) {
        player.setRespawnPosition(dimension, pos.above(), player.getYRot(), true, false);
        CompoundTag mark = new CompoundTag();
        mark.putString("dimension", dimension.location().toString());
        mark.putLong("pos", pos.above().asLong());
        player.getPersistentData().put(BEACON_KEY, mark);
    }

    @SubscribeEvent
    public static void onRespawn(PlayerEvent.PlayerRespawnEvent event) {
        if (event.isEndConquered() || !(event.getEntity() instanceof ServerPlayer player)
                || !player.getPersistentData().contains(BEACON_KEY)) {
            return;
        }
        CompoundTag mark = player.getPersistentData().getCompound(BEACON_KEY);
        BlockPos respawn = player.getRespawnPosition();
        if (respawn == null || respawn.asLong() != mark.getLong("pos")
                || !mark.getString("dimension").equals(player.getRespawnDimension().location().toString())) {
            return; // the player has since chosen a bed or anchor
        }
        long now = player.serverLevel().getGameTime();
        long last = player.getPersistentData().contains(LAST_KEY) ? player.getPersistentData().getLong(LAST_KEY)
                : ExpeditionBeaconRules.NEVER;
        if (ExpeditionBeaconRules.available(last, now)) {
            player.getPersistentData().putLong(LAST_KEY, now);
            return;
        }
        ServerLevel overworld = player.server.overworld();
        BlockPos spawn = overworld.getSharedSpawnPos();
        player.teleportTo(overworld, spawn.getX() + 0.5, spawn.getY(), spawn.getZ() + 0.5, player.getYRot(), player.getXRot());
        player.displayClientMessage(Component.translatable("cdg.beacon.cooling_down",
                ExpeditionBeaconRules.minutesLeft(last, now)), false);
    }
}
