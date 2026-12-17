package org.epochsofgenesis.block;

import net.minecraft.world.item.BlockItem;
import net.minecraft.world.level.block.state.BlockBehaviour;
import net.neoforged.bus.api.IEventBus;
import net.neoforged.neoforge.registries.DeferredBlock;
import net.neoforged.neoforge.registries.DeferredItem;
import net.neoforged.neoforge.registries.DeferredRegister;

/** Registry entries of the Expedition Beacon (ITM-001). */
public final class ExpeditionBeaconBlocks {
    public static final DeferredRegister.Blocks BLOCKS = DeferredRegister.createBlocks("cdg");
    public static final DeferredBlock<ExpeditionBeaconBlock> EXPEDITION_BEACON = BLOCKS.registerBlock(
            "expedition_beacon", ExpeditionBeaconBlock::new,
            BlockBehaviour.Properties.of().strength(3.0F, 6.0F).requiresCorrectToolForDrops().lightLevel(state -> 12));
    public static final DeferredItem<BlockItem> EXPEDITION_BEACON_ITEM =
            org.epochsofgenesis.item.GadgetItems.ITEMS.registerSimpleBlockItem(EXPEDITION_BEACON);

    private ExpeditionBeaconBlocks() {}

    public static void register(IEventBus modBus) {
        BLOCKS.register(modBus);
    }
}
