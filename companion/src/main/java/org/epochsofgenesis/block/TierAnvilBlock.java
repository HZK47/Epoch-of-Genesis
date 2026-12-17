package org.epochsofgenesis.block;

import net.minecraft.core.BlockPos;
import net.minecraft.network.chat.Component;
import net.minecraft.world.MenuProvider;
import net.minecraft.world.SimpleMenuProvider;
import net.minecraft.world.inventory.ContainerLevelAccess;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.AnvilBlock;
import net.minecraft.world.level.block.state.BlockState;

/** An anvil whose enchantment ceiling is its tier (ANV-001); it never chips or breaks. */
public final class TierAnvilBlock extends AnvilBlock {
    private static final Component TITLE = Component.translatable("container.repair");
    private final int tier;

    public TierAnvilBlock(Properties properties, int tier) {
        super(properties);
        this.tier = tier;
    }

    @Override
    public MenuProvider getMenuProvider(BlockState state, Level level, BlockPos pos) {
        return new SimpleMenuProvider((id, inventory, player) ->
                new TierAnvilMenu(id, inventory, ContainerLevelAccess.create(level, pos), tier), TITLE);
    }
}
