package org.epochsofgenesis.item;

import java.util.ArrayList;
import java.util.List;
import net.minecraft.core.BlockPos;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.InteractionResult;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.context.UseOnContext;
import net.neoforged.neoforge.common.Tags;
import org.epochsofgenesis.progression.EraData;

/** Seismic Charge (ITM-001, Era II): set off on a block, it reports every ore in the 9x9x9 cube around it. */
public final class SeismicChargeItem extends Item {
    public SeismicChargeItem(Properties properties) {
        super(properties);
    }

    @Override
    public InteractionResult useOn(UseOnContext context) {
        if (!(context.getLevel() instanceof ServerLevel level) || !(context.getPlayer() instanceof ServerPlayer player)) {
            return InteractionResult.sidedSuccess(context.getLevel().isClientSide);
        }
        if (EraData.get(level.getServer()).era() < SeismicScan.ERA) {
            player.displayClientMessage(Component.translatable("cdg.seismic.too_early", SeismicScan.ERA), true);
            return InteractionResult.FAIL;
        }
        BlockPos centre = context.getClickedPos();
        List<String> ores = new ArrayList<>();
        for (BlockPos pos : BlockPos.betweenClosed(centre.offset(-SeismicScan.RADIUS, -SeismicScan.RADIUS, -SeismicScan.RADIUS),
                centre.offset(SeismicScan.RADIUS, SeismicScan.RADIUS, SeismicScan.RADIUS))) {
            var state = level.getBlockState(pos);
            if (state.is(Tags.Blocks.ORES)) {
                ores.add(BuiltInRegistries.BLOCK.getKey(state.getBlock()).toString());
            }
        }
        var counts = SeismicScan.tally(ores);
        if (counts.isEmpty()) {
            player.sendSystemMessage(Component.translatable("cdg.seismic.none"));
        } else {
            player.sendSystemMessage(Component.translatable("cdg.seismic.header", SeismicScan.cubeEdge(), ores.size()));
            counts.forEach((id, count) -> player.sendSystemMessage(Component.literal(" " + count + "x " + id)));
        }
        context.getItemInHand().shrink(1);
        return InteractionResult.CONSUME;
    }
}
