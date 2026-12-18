package org.epochsofgenesis.block;

import net.minecraft.world.item.BlockItem;
import net.minecraft.world.level.block.SoundType;
import net.minecraft.world.level.block.state.BlockBehaviour;
import net.neoforged.bus.api.IEventBus;
import net.neoforged.neoforge.registries.DeferredBlock;
import net.neoforged.neoforge.registries.DeferredItem;
import net.neoforged.neoforge.registries.DeferredRegister;

/** Registry entries of the Blueprint Table (ITM-001, AD-066). */
public final class BlueprintTableBlocks {
    public static final DeferredRegister.Blocks BLOCKS = DeferredRegister.createBlocks("cdg");

    public static final DeferredBlock<BlueprintTableBlock> BLUEPRINT_TABLE = BLOCKS.registerBlock(
            "blueprint_table", BlueprintTableBlock::new,
            BlockBehaviour.Properties.of().strength(2.5F).sound(SoundType.WOOD));
    public static final DeferredItem<BlockItem> BLUEPRINT_TABLE_ITEM =
            org.epochsofgenesis.item.GadgetItems.ITEMS.registerSimpleBlockItem(BLUEPRINT_TABLE);

    private BlueprintTableBlocks() {}

    public static void register(IEventBus modBus) {
        BLOCKS.register(modBus);
    }
}
