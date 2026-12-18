package org.epochsofgenesis.bootstrap;

import net.neoforged.bus.api.IEventBus;
import net.neoforged.fml.ModContainer;
import net.neoforged.fml.common.Mod;
import net.neoforged.fml.config.ModConfig;
import org.epochsofgenesis.config.CdgServerConfig;
import org.epochsofgenesis.item.GadgetItems;

/** Mod entrypoint: registers the server config only; gameplay adapters are added separately. */
@Mod(CdgCore.MOD_ID)
public final class CdgCore {
    public static final String MOD_ID = "cdg_core";
    public static final String RESOURCE_NAMESPACE = "cdg";

    public CdgCore(IEventBus modBus, ModContainer container) {
        GadgetItems.register(modBus);
        org.epochsofgenesis.block.RiftBlocks.register(modBus);
        org.epochsofgenesis.block.AnvilBlocks.register(modBus);
        org.epochsofgenesis.block.ChronoAnchorBlocks.register(modBus);
        org.epochsofgenesis.block.ArcaneDynamoBlocks.register(modBus);
        org.epochsofgenesis.block.ExpeditionBeaconBlocks.register(modBus);
        org.epochsofgenesis.block.RelayBlocks.register(modBus);
        org.epochsofgenesis.block.BlueprintTableBlocks.register(modBus);
        org.epochsofgenesis.gear.GradeComponents.register(modBus);
        org.epochsofgenesis.events.LootModifiers.register(modBus);
        org.epochsofgenesis.block.CapacitorBlocks.register(modBus);
        org.epochsofgenesis.entity.CombatLogEntities.register(modBus);
        modBus.addListener((net.neoforged.fml.event.lifecycle.FMLCommonSetupEvent setup) -> setup.enqueueWork(() -> {
            if (net.neoforged.fml.ModList.get().isLoaded("waystones")) {
                org.epochsofgenesis.travel.WaystonesAdapter.register();
            }
        }));
        org.epochsofgenesis.item.GadgetCells.register(modBus);
        org.epochsofgenesis.item.HazardSuits.register(modBus);
        container.registerConfig(ModConfig.Type.SERVER, CdgServerConfig.SPEC, "cdg-server.toml");
    }
}
