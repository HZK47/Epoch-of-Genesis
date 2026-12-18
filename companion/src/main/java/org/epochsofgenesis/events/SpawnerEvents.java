package org.epochsofgenesis.events;

import java.util.ArrayList;
import java.util.List;
import net.minecraft.core.BlockPos;
import net.minecraft.world.entity.MobSpawnType;
import net.minecraft.world.level.ServerLevelAccessor;
import net.neoforged.bus.api.SubscribeEvent;
import net.neoforged.fml.common.EventBusSubscriber;
import net.neoforged.neoforge.capabilities.Capabilities;
import net.neoforged.neoforge.energy.IEnergyStorage;
import net.neoforged.neoforge.event.entity.living.FinalizeSpawnEvent;
import org.epochsofgenesis.bootstrap.CdgCore;
import org.epochsofgenesis.combat.SpawnerToll;
import org.epochsofgenesis.config.CdgServerConfig;

/**
 * CAP-012 (AD-072): a mob that a spawner block creates costs FE, drawn from an energy block within a few blocks of
 * the spawn. With no payer the spawn is cancelled. Only spawner-block spawns are covered; other mob farms are not.
 */
@EventBusSubscriber(modid = CdgCore.MOD_ID)
public final class SpawnerEvents {
    private SpawnerEvents() {}

    @SubscribeEvent
    public static void onFinalizeSpawn(FinalizeSpawnEvent event) {
        if (event.getSpawnType() != MobSpawnType.SPAWNER) {
            return;
        }
        CdgServerConfig cfg = CdgServerConfig.get();
        int cost = cfg.spawnerFe();
        if (cost <= 0) {
            return;
        }
        ServerLevelAccessor accessor = event.getLevel();
        BlockPos centre = BlockPos.containing(event.getX(), event.getY(), event.getZ());
        int radius = cfg.spawnerSearchRadius();
        List<SpawnerToll.Source> sources = new ArrayList<>();
        for (BlockPos pos : BlockPos.betweenClosed(centre.offset(-radius, -radius, -radius), centre.offset(radius, radius, radius))) {
            if (!accessor.hasChunkAt(pos)) {
                continue;
            }
            IEnergyStorage storage = accessor.getLevel().getCapability(Capabilities.EnergyStorage.BLOCK, pos.immutable(), null);
            if (storage != null && storage.canExtract()) {
                sources.add((fe, simulate) -> storage.extractEnergy(fe, simulate));
            }
        }
        if (!SpawnerToll.pay(sources, cost)) {
            event.setSpawnCancelled(true);
        }
    }
}
