package org.epochsofgenesis.events;

import java.util.ArrayList;
import java.util.List;
import net.minecraft.core.BlockPos;
import net.minecraft.core.registries.Registries;
import net.minecraft.network.protocol.game.ClientboundBlockUpdatePacket;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.tags.TagKey;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.state.BlockState;
import net.neoforged.bus.api.SubscribeEvent;
import net.neoforged.fml.common.EventBusSubscriber;
import net.neoforged.neoforge.event.tick.PlayerTickEvent;
import org.epochsofgenesis.bootstrap.CdgCore;
import org.epochsofgenesis.item.ProspectorDraught;
import org.epochsofgenesis.item.ProspectorDraughtItem;

/**
 * DRA-002: while a Prospector's Draught lasts, the server sends the real block state of every ore of the tier's
 * families within the tier's radius, so an anti-xray plugin that hides ores in chunk data still shows them there and
 * only there. Ores come from the common tags {@code c:ores/<family>}. The highlight through stone is client work
 * (not built); blocks stay revealed on the client until their chunk is sent again after the effect ends.
 */
@EventBusSubscriber(modid = CdgCore.MOD_ID)
public final class DraughtRevealEvents {
    /** Re-send interval; a 49x49x49 scan at the widest radius is cheap at this rate and only runs for active players. */
    static final int INTERVAL_TICKS = 100;

    private DraughtRevealEvents() {}

    @SubscribeEvent
    public static void onPlayerTick(PlayerTickEvent.Post event) {
        if (!(event.getEntity() instanceof ServerPlayer player) || !(player.level() instanceof ServerLevel level)
                || player.tickCount % INTERVAL_TICKS != 0) {
            return;
        }
        var data = player.getPersistentData();
        if (data.getLong(ProspectorDraughtItem.ACTIVE_UNTIL_KEY) <= level.getGameTime()) {
            return;
        }
        ProspectorDraught.Tier tier;
        try {
            tier = ProspectorDraught.Tier.valueOf(data.getString(ProspectorDraughtItem.ACTIVE_TIER_KEY));
        } catch (IllegalArgumentException e) {
            return;
        }
        for (BlockPos pos : revealedOres(level, player.blockPosition(), tier)) {
            player.connection.send(new ClientboundBlockUpdatePacket(pos, level.getBlockState(pos)));
        }
    }

    /** Ore positions of the tier's families inside its radius (a sphere, matching {@link ProspectorDraught#revealsAt}). */
    public static List<BlockPos> revealedOres(ServerLevel level, BlockPos center, ProspectorDraught.Tier tier) {
        int r = tier.radiusBlocks;
        List<TagKey<Block>> tags = new ArrayList<>();
        for (String family : tier.ores) {
            tags.add(TagKey.create(Registries.BLOCK, ResourceLocation.fromNamespaceAndPath("c", "ores/" + family)));
        }
        List<BlockPos> found = new ArrayList<>();
        BlockPos.MutableBlockPos pos = new BlockPos.MutableBlockPos();
        for (int dx = -r; dx <= r; dx++) {
            for (int dy = -r; dy <= r; dy++) {
                for (int dz = -r; dz <= r; dz++) {
                    if (!ProspectorDraught.revealsAt(tier, Math.sqrt(dx * dx + dy * dy + dz * dz), true)) {
                        continue;
                    }
                    pos.set(center.getX() + dx, center.getY() + dy, center.getZ() + dz);
                    if (!level.isLoaded(pos)) {
                        continue;
                    }
                    BlockState state = level.getBlockState(pos);
                    for (TagKey<Block> tag : tags) {
                        if (state.is(tag)) {
                            found.add(pos.immutable());
                            break;
                        }
                    }
                }
            }
        }
        return found;
    }
}
