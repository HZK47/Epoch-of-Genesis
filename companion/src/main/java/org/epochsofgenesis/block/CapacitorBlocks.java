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

/** Registry entries of the Waystone Capacitor (TRV-003). */
public final class CapacitorBlocks {
    public static final DeferredRegister.Blocks BLOCKS = DeferredRegister.createBlocks("cdg");
    public static final DeferredRegister<BlockEntityType<?>> BLOCK_ENTITIES =
            DeferredRegister.create(Registries.BLOCK_ENTITY_TYPE, "cdg");

    public static final DeferredBlock<WaystoneCapacitorBlock> WAYSTONE_CAPACITOR = BLOCKS.registerBlock(
            "waystone_capacitor", WaystoneCapacitorBlock::new,
            BlockBehaviour.Properties.of().strength(3.0F, 6.0F).requiresCorrectToolForDrops());

    public static final DeferredItem<BlockItem> WAYSTONE_CAPACITOR_ITEM =
            org.epochsofgenesis.item.GadgetItems.ITEMS.registerSimpleBlockItem(WAYSTONE_CAPACITOR);

    public static final DeferredHolder<BlockEntityType<?>, BlockEntityType<WaystoneCapacitorBlockEntity>> CAPACITOR_ENTITY =
            BLOCK_ENTITIES.register("waystone_capacitor", () -> BlockEntityType.Builder
                    .of(WaystoneCapacitorBlockEntity::new, WAYSTONE_CAPACITOR.get()).build(null));

    private CapacitorBlocks() {}

    public static void register(IEventBus modBus) {
        BLOCKS.register(modBus);
        BLOCK_ENTITIES.register(modBus);
        modBus.addListener(CapacitorBlocks::registerCapabilities);
    }

    private static void registerCapabilities(RegisterCapabilitiesEvent event) {
        event.registerBlockEntity(Capabilities.EnergyStorage.BLOCK, CAPACITOR_ENTITY.get(),
                (entity, side) -> entity.energy());
    }
}
