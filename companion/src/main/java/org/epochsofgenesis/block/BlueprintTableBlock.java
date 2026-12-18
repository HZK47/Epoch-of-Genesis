package org.epochsofgenesis.block;

import java.util.HashSet;
import java.util.List;
import java.util.Set;
import net.minecraft.core.BlockPos;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.network.chat.Component;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.InteractionResult;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.phys.BlockHitResult;
import net.neoforged.fml.ModList;
import org.epochsofgenesis.progression.EraData;

/**
 * Blueprint Table (ITM-001, Era III, AD-066): a workstation that hands out Structurize's Scan Tool and Build Tool
 * (whatever the player lacks). Scans made with the Scan Tool are placed with the Build Tool and built by a
 * MineColonies Builder; the table does not talk to MineColonies itself.
 */
public final class BlueprintTableBlock extends Block {
    public BlueprintTableBlock(Properties properties) {
        super(properties);
    }

    @Override
    protected InteractionResult useWithoutItem(BlockState state, Level level, BlockPos pos, Player player, BlockHitResult hit) {
        if (!(level instanceof ServerLevel server)) {
            return InteractionResult.SUCCESS;
        }
        if (EraData.get(server.getServer()).era() < BlueprintTableRules.ERA) {
            player.displayClientMessage(Component.translatable("cdg.blueprint_table.too_early", BlueprintTableRules.ERA), true);
            return InteractionResult.CONSUME;
        }
        if (!ModList.get().isLoaded("structurize")) {
            player.displayClientMessage(Component.translatable("cdg.blueprint_table.no_structurize"), true);
            return InteractionResult.CONSUME;
        }
        Set<String> carried = new HashSet<>();
        for (ItemStack stack : player.getInventory().items) {
            if (!stack.isEmpty()) {
                carried.add(BuiltInRegistries.ITEM.getKey(stack.getItem()).toString());
            }
        }
        List<String> missing = BlueprintTableRules.missing(carried);
        if (missing.isEmpty()) {
            player.displayClientMessage(Component.translatable("cdg.blueprint_table.have_all"), true);
            return InteractionResult.CONSUME;
        }
        for (String id : missing) {
            BuiltInRegistries.ITEM.getOptional(ResourceLocation.parse(id)).ifPresent(i -> {
                ItemStack give = new ItemStack(i);
                if (!player.getInventory().add(give)) {
                    player.drop(give, false);
                }
            });
        }
        player.displayClientMessage(Component.translatable("cdg.blueprint_table.issued", missing.size()), true);
        return InteractionResult.CONSUME;
    }
}
