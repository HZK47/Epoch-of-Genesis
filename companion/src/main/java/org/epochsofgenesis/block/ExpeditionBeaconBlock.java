package org.epochsofgenesis.block;

import net.minecraft.core.BlockPos;
import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.InteractionResult;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.phys.BlockHitResult;
import org.epochsofgenesis.events.ExpeditionBeaconEvents;

/** Marks a realm camp: using it makes it the player's respawn point, with a cooldown (ITM-001, Era III). */
public final class ExpeditionBeaconBlock extends Block {
    public ExpeditionBeaconBlock(Properties properties) {
        super(properties);
    }

    @Override
    protected InteractionResult useWithoutItem(BlockState state, Level level, BlockPos pos, Player player, BlockHitResult hit) {
        if (player instanceof ServerPlayer serverPlayer) {
            ExpeditionBeaconEvents.bind(serverPlayer, level.dimension(), pos);
            serverPlayer.displayClientMessage(Component.translatable("cdg.beacon.bound"), true);
        }
        return InteractionResult.sidedSuccess(level.isClientSide);
    }
}
