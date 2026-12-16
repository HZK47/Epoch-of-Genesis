package org.epochsofgenesis.block;

import net.minecraft.world.item.BlockItem;
import net.minecraft.world.level.block.state.BlockBehaviour;
import net.neoforged.bus.api.IEventBus;
import net.neoforged.neoforge.registries.DeferredBlock;
import net.neoforged.neoforge.registries.DeferredItem;
import net.neoforged.neoforge.registries.DeferredRegister;

/** Registry entries of the Rift Anchor (TRV-005). */
public final class RiftBlocks {
    public static final DeferredRegister.Blocks BLOCKS = DeferredRegister.createBlocks("cdg");
    public static final DeferredBlock<RiftAnchorBlock> RIFT_ANCHOR = BLOCKS.registerBlock(
            "rift_anchor", RiftAnchorBlock::new, BlockBehaviour.Properties.of().strength(5.0F, 12.0F).requiresCorrectToolForDrops());
    public static final DeferredItem<BlockItem> RIFT_ANCHOR_ITEM =
            org.epochsofgenesis.item.GadgetItems.ITEMS.registerSimpleBlockItem(RIFT_ANCHOR);

    private RiftBlocks() {}

    public static void register(IEventBus modBus) {
        BLOCKS.register(modBus);
    }
}
