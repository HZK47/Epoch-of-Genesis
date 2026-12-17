package org.epochsofgenesis.block;

import com.mojang.serialization.MapCodec;
import net.minecraft.core.BlockPos;
import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.InteractionResult;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.BaseEntityBlock;
import net.minecraft.world.level.block.RenderShape;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.level.block.entity.BlockEntityTicker;
import net.minecraft.world.level.block.entity.BlockEntityType;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.phys.BlockHitResult;

/** Holds its own chunk loaded for one hour once powered and used (ITM-001, Era V). */
public final class ChronoAnchorBlock extends BaseEntityBlock {
    public static final MapCodec<ChronoAnchorBlock> CODEC = simpleCodec(ChronoAnchorBlock::new);

    public ChronoAnchorBlock(Properties properties) {
        super(properties);
    }

    @Override
    protected MapCodec<? extends BaseEntityBlock> codec() {
        return CODEC;
    }

    @Override
    public BlockEntity newBlockEntity(BlockPos pos, BlockState state) {
        return new ChronoAnchorBlockEntity(pos, state);
    }

    @Override
    protected RenderShape getRenderShape(BlockState state) {
        return RenderShape.MODEL;
    }

    @Override
    public <T extends BlockEntity> BlockEntityTicker<T> getTicker(Level level, BlockState state, BlockEntityType<T> type) {
        return level.isClientSide ? null
                : createTickerHelper(type, ChronoAnchorBlocks.CHRONO_ANCHOR_ENTITY.get(), ChronoAnchorBlockEntity::serverTick);
    }

    @Override
    protected InteractionResult useWithoutItem(BlockState state, Level level, BlockPos pos, Player player, BlockHitResult hit) {
        if (!(level instanceof ServerLevel server) || !(level.getBlockEntity(pos) instanceof ChronoAnchorBlockEntity anchor)) {
            return InteractionResult.SUCCESS;
        }
        long now = server.getGameTime();
        if (ChronoAnchorRules.isActive(anchor.activeUntil(), now)) {
            player.displayClientMessage(Component.translatable("cdg.chrono_anchor.active",
                    ChronoAnchorRules.minutesLeft(anchor.activeUntil(), now)), true);
        } else if (anchor.activate(server)) {
            player.displayClientMessage(Component.translatable("cdg.chrono_anchor.started"), true);
        } else {
            player.displayClientMessage(Component.translatable("cdg.chrono_anchor.unpowered",
                    anchor.stored(), ChronoAnchorRules.COST_FE), true);
        }
        return InteractionResult.CONSUME;
    }
}
