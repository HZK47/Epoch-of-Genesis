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

/** Registry entries of the Arcane Dynamo (ENG-003). */
public final class ArcaneDynamoBlocks {
    public static final DeferredRegister.Blocks BLOCKS = DeferredRegister.createBlocks("cdg");
    public static final DeferredRegister<BlockEntityType<?>> BLOCK_ENTITIES =
            DeferredRegister.create(Registries.BLOCK_ENTITY_TYPE, "cdg");

    public static final DeferredBlock<ArcaneDynamoBlock> ARCANE_DYNAMO = BLOCKS.registerBlock(
            "arcane_dynamo", ArcaneDynamoBlock::new,
            BlockBehaviour.Properties.of().strength(3.5F, 6.0F).requiresCorrectToolForDrops());
    public static final DeferredItem<BlockItem> ARCANE_DYNAMO_ITEM =
            org.epochsofgenesis.item.GadgetItems.ITEMS.registerSimpleBlockItem(ARCANE_DYNAMO);
    public static final DeferredHolder<BlockEntityType<?>, BlockEntityType<ArcaneDynamoBlockEntity>> ARCANE_DYNAMO_ENTITY =
            BLOCK_ENTITIES.register("arcane_dynamo", () -> BlockEntityType.Builder
                    .of(ArcaneDynamoBlockEntity::new, ARCANE_DYNAMO.get()).build(null));

    private ArcaneDynamoBlocks() {}

    public static void register(IEventBus modBus) {
        BLOCKS.register(modBus);
        BLOCK_ENTITIES.register(modBus);
        modBus.addListener(ArcaneDynamoBlocks::registerCapabilities);
    }

    private static void registerCapabilities(RegisterCapabilitiesEvent event) {
        event.registerBlockEntity(Capabilities.EnergyStorage.BLOCK, ARCANE_DYNAMO_ENTITY.get(),
                (entity, side) -> entity.energy());
    }
}
