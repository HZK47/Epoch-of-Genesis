package org.epochsofgenesis.block;

import com.mojang.serialization.MapCodec;
import net.minecraft.core.BlockPos;
import net.minecraft.world.level.block.BaseEntityBlock;
import net.minecraft.world.level.block.RenderShape;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.level.block.state.BlockState;

/** Pack block placed under a waystone to power its warps (TRV-003). */
public final class WaystoneCapacitorBlock extends BaseEntityBlock {
    public static final MapCodec<WaystoneCapacitorBlock> CODEC = simpleCodec(WaystoneCapacitorBlock::new);

    public WaystoneCapacitorBlock(Properties properties) {
        super(properties);
    }

    @Override
    protected MapCodec<? extends BaseEntityBlock> codec() {
        return CODEC;
    }

    @Override
    public BlockEntity newBlockEntity(BlockPos pos, BlockState state) {
        return new WaystoneCapacitorBlockEntity(pos, state);
    }

    @Override
    protected RenderShape getRenderShape(BlockState state) {
        return RenderShape.MODEL; // BaseEntityBlock defaults to invisible
    }
}
