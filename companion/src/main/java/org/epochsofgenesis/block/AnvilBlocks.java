package org.epochsofgenesis.block;

import net.minecraft.world.item.BlockItem;
import net.minecraft.world.level.block.state.BlockBehaviour;
import net.neoforged.bus.api.IEventBus;
import net.neoforged.neoforge.registries.DeferredBlock;
import net.neoforged.neoforge.registries.DeferredItem;
import net.neoforged.neoforge.registries.DeferredRegister;
import org.epochsofgenesis.combat.AnvilTiers;

/** The Reinforced, Arcane and Primordial anvils (ANV-001). The Draconic anvil is the Enhanced Anvil block. */
public final class AnvilBlocks {
    public static final DeferredRegister.Blocks BLOCKS = DeferredRegister.createBlocks("cdg");
    public static final DeferredBlock<TierAnvilBlock> REINFORCED_ANVIL = anvil("reinforced_anvil", AnvilTiers.REINFORCED);
    public static final DeferredBlock<TierAnvilBlock> ARCANE_ANVIL = anvil("arcane_anvil", AnvilTiers.ARCANE);
    public static final DeferredBlock<TierAnvilBlock> PRIMORDIAL_ANVIL = anvil("primordial_anvil", AnvilTiers.PRIMORDIAL);
    public static final DeferredItem<BlockItem> REINFORCED_ANVIL_ITEM = item(REINFORCED_ANVIL);
    public static final DeferredItem<BlockItem> ARCANE_ANVIL_ITEM = item(ARCANE_ANVIL);
    public static final DeferredItem<BlockItem> PRIMORDIAL_ANVIL_ITEM = item(PRIMORDIAL_ANVIL);

    private AnvilBlocks() {}

    private static DeferredBlock<TierAnvilBlock> anvil(String name, int tier) {
        return BLOCKS.registerBlock(name, props -> new TierAnvilBlock(props, tier),
                BlockBehaviour.Properties.ofFullCopy(net.minecraft.world.level.block.Blocks.ANVIL));
    }

    private static DeferredItem<BlockItem> item(DeferredBlock<TierAnvilBlock> block) {
        return org.epochsofgenesis.item.GadgetItems.ITEMS.registerSimpleBlockItem(block);
    }

    public static void register(IEventBus modBus) {
        BLOCKS.register(modBus);
    }
}
