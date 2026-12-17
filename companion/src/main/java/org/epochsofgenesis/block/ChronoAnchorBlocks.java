package org.epochsofgenesis.block;

import net.minecraft.core.registries.Registries;
import net.minecraft.world.item.BlockItem;
import net.minecraft.world.level.block.entity.BlockEntityType;
import net.minecraft.world.level.block.state.BlockBehaviour;
import net.neoforged.bus.api.IEventBus;
import net.neoforged.neoforge.capabilities.Capabilities;
import net.neoforged.neoforge.capabilities.RegisterCapabilitiesEvent;
import net.neoforged.neoforge.registries.DeferredBlock;
import net.neoforged.neoforge.registries.DeferredHolder;
import net.neoforged.neoforge.registries.DeferredItem;
import net.neoforged.neoforge.registries.DeferredRegister;

/** Registry entries of the Chrono Anchor (ITM-001). */
public final class ChronoAnchorBlocks {
    public static final DeferredRegister.Blocks BLOCKS = DeferredRegister.createBlocks("cdg");
    public static final DeferredRegister<BlockEntityType<?>> BLOCK_ENTITIES =
            DeferredRegister.create(Registries.BLOCK_ENTITY_TYPE, "cdg");

    public static final DeferredBlock<ChronoAnchorBlock> CHRONO_ANCHOR = BLOCKS.registerBlock(
            "chrono_anchor", ChronoAnchorBlock::new,
            BlockBehaviour.Properties.of().strength(5.0F, 12.0F).requiresCorrectToolForDrops());
    public static final DeferredItem<BlockItem> CHRONO_ANCHOR_ITEM =
            org.epochsofgenesis.item.GadgetItems.ITEMS.registerSimpleBlockItem(CHRONO_ANCHOR);
    public static final DeferredHolder<BlockEntityType<?>, BlockEntityType<ChronoAnchorBlockEntity>> CHRONO_ANCHOR_ENTITY =
            BLOCK_ENTITIES.register("chrono_anchor", () -> BlockEntityType.Builder
                    .of(ChronoAnchorBlockEntity::new, CHRONO_ANCHOR.get()).build(null));

    private ChronoAnchorBlocks() {}

    public static void register(IEventBus modBus) {
        BLOCKS.register(modBus);
        BLOCK_ENTITIES.register(modBus);
        modBus.addListener(ChronoAnchorBlocks::registerCapabilities);
    }

    private static void registerCapabilities(RegisterCapabilitiesEvent event) {
        event.registerBlockEntity(Capabilities.EnergyStorage.BLOCK, CHRONO_ANCHOR_ENTITY.get(),
                (entity, side) -> entity.energy());
    }
}
