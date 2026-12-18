package org.epochsofgenesis.item;

import java.util.Map;
import java.util.TreeMap;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.InteractionResultHolder;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.chunk.LevelChunk;
import net.minecraft.world.level.chunk.LevelChunkSection;
import net.neoforged.neoforge.common.Tags;
import org.epochsofgenesis.progression.EraData;

/**
 * Survey Drone remote (ITM-001, Era VI, AD-060): reports the ores in the loaded chunks of a 512-block area around
 * the user. It reads each chunk section's palette counts instead of walking blocks, so one use stays cheap.
 */
public final class SurveyDroneItem extends Item {
    public SurveyDroneItem(Properties properties) {
        super(properties);
    }

    @Override
    public InteractionResultHolder<ItemStack> use(Level level, Player player, InteractionHand hand) {
        ItemStack stack = player.getItemInHand(hand);
        if (!(level instanceof ServerLevel server) || !(player instanceof ServerPlayer user)) {
            return InteractionResultHolder.sidedSuccess(stack, level.isClientSide);
        }
        if (EraData.get(server.getServer()).era() < SurveyDroneScan.ERA) {
            user.displayClientMessage(Component.translatable("cdg.survey_drone.too_early", SurveyDroneScan.ERA), true);
            return InteractionResultHolder.fail(stack);
        }
        if (user.getCooldowns().isOnCooldown(this)) {
            return InteractionResultHolder.fail(stack);
        }
        Map<String, Integer> counts = new TreeMap<>();
        int scanned = 0;
        int firstX = SurveyDroneScan.firstChunk(user.chunkPosition().x);
        int firstZ = SurveyDroneScan.firstChunk(user.chunkPosition().z);
        for (int cx = firstX; cx < firstX + SurveyDroneScan.CHUNK_SPAN; cx++) {
            for (int cz = firstZ; cz < firstZ + SurveyDroneScan.CHUNK_SPAN; cz++) {
                LevelChunk chunk = server.getChunkSource().getChunkNow(cx, cz);
                if (chunk == null) {
                    continue;
                }
                scanned++;
                for (LevelChunkSection section : chunk.getSections()) {
                    if (!section.hasOnlyAir()) {
                        section.getStates().count((state, n) -> {
                            if (state.is(Tags.Blocks.ORES)) {
                                counts.merge(BuiltInRegistries.BLOCK.getKey(state.getBlock()).toString(), n, Integer::sum);
                            }
                        });
                    }
                }
            }
        }
        user.getCooldowns().addCooldown(this, SurveyDroneScan.COOLDOWN_TICKS);
        user.sendSystemMessage(Component.translatable("cdg.survey_drone.header", SurveyDroneScan.AREA_BLOCKS, scanned));
        if (counts.isEmpty()) {
            user.sendSystemMessage(Component.translatable("cdg.survey_drone.none"));
        } else {
            SurveyDroneScan.top(counts).forEach(e -> user.sendSystemMessage(Component.literal(" " + e.getValue() + "x " + e.getKey())));
        }
        return InteractionResultHolder.success(stack);
    }
}
