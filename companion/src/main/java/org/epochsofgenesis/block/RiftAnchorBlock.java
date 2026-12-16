package org.epochsofgenesis.block;

import net.minecraft.core.BlockPos;
import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.state.BlockState;

/**
 * Rift Anchor (TRV-005): the placer's one return point. A second anchor is refused and the block is given
 * back. Jumping to it is {@code /cdg rift}, see {@code RiftTravel}.
 */
public final class RiftAnchorBlock extends Block {
    public RiftAnchorBlock(Properties properties) {
        super(properties);
    }

    @Override
    public void setPlacedBy(Level level, BlockPos pos, BlockState state, LivingEntity placer, ItemStack stack) {
        if (!(level instanceof ServerLevel server) || !(placer instanceof ServerPlayer player)) {
            return;
        }
        RiftAnchorData data = RiftAnchorData.get(server.getServer());
        if (data.has(player.getUUID())) {
            level.destroyBlock(pos, false);
            player.getInventory().add(new ItemStack(this));
            player.displayClientMessage(Component.translatable("cdg.rift.second_anchor"), true);
            return;
        }
        data.put(player.getUUID(), new RiftAnchorData.Anchor(level.dimension(), pos.immutable()));
    }

    @Override
    protected void onRemove(BlockState state, Level level, BlockPos pos, BlockState newState, boolean moved) {
        if (level instanceof ServerLevel server && !state.is(newState.getBlock())) {
            RiftAnchorData.get(server.getServer()).remove(new RiftAnchorData.Anchor(level.dimension(), pos.immutable()));
        }
        super.onRemove(state, level, pos, newState, moved);
    }
}
