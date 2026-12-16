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

/** Registry entries of the Relay Gate (TRV-004). */
public final class RelayBlocks {
    public static final DeferredRegister.Blocks BLOCKS = DeferredRegister.createBlocks("cdg");
    public static final DeferredRegister<BlockEntityType<?>> BLOCK_ENTITIES =
            DeferredRegister.create(Registries.BLOCK_ENTITY_TYPE, "cdg");

    public static final DeferredBlock<RelayGateBlock> RELAY_GATE = BLOCKS.registerBlock(
            "relay_gate", RelayGateBlock::new, BlockBehaviour.Properties.of().strength(4.0F, 8.0F).requiresCorrectToolForDrops());
    public static final DeferredItem<BlockItem> RELAY_GATE_ITEM =
            org.epochsofgenesis.item.GadgetItems.ITEMS.registerSimpleBlockItem(RELAY_GATE);
    public static final DeferredHolder<BlockEntityType<?>, BlockEntityType<RelayGateBlockEntity>> RELAY_ENTITY =
            BLOCK_ENTITIES.register("relay_gate", () -> BlockEntityType.Builder
                    .of(RelayGateBlockEntity::new, RELAY_GATE.get()).build(null));

    private RelayBlocks() {}

    public static void register(IEventBus modBus) {
        BLOCKS.register(modBus);
        BLOCK_ENTITIES.register(modBus);
        modBus.addListener(RelayBlocks::registerCapabilities);
    }

    private static void registerCapabilities(RegisterCapabilitiesEvent event) {
        event.registerBlockEntity(Capabilities.EnergyStorage.BLOCK, RELAY_ENTITY.get(), (entity, side) -> entity.energy());
    }
}
