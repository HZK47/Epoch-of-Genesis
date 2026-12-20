package org.epochsofgenesis.events;

import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.item.ItemStack;
import net.neoforged.bus.api.SubscribeEvent;
import net.neoforged.fml.common.EventBusSubscriber;
import net.neoforged.neoforge.capabilities.Capabilities;
import net.neoforged.neoforge.energy.IEnergyStorage;
import net.neoforged.neoforge.event.level.BlockEvent;
import org.epochsofgenesis.bootstrap.CdgCore;
import org.epochsofgenesis.combat.FeUpkeep;
import org.epochsofgenesis.config.CdgServerConfig;

/**
 * CAP-009 (AD-085): a worn, damageable tool that stores FE pays [upkeep] fePerUse per block broken and is repaired by
 * the one point of wear that break is about to cost it, so a powered tool does not wear while it has charge.
 */
@EventBusSubscriber(modid = CdgCore.MOD_ID)
public final class FeUpkeepEvents {
    private FeUpkeepEvents() {}

    @SubscribeEvent
    public static void onBreak(BlockEvent.BreakEvent event) {
        if (!(event.getPlayer() instanceof ServerPlayer player) || player.isCreative()) {
            return;
        }
        ItemStack tool = player.getMainHandItem();
        if (!tool.isDamageableItem() || tool.getDamageValue() <= 0) {
            return;
        }
        int cost = CdgServerConfig.get().upkeepFe();
        IEnergyStorage energy = tool.getCapability(Capabilities.EnergyStorage.ITEM);
        if (cost <= 0 || energy == null || !energy.canExtract()) {
            return;
        }
        pay(tool, energy, cost);
    }

    /** Takes {@code cost} FE and repairs one point of wear; returns false (tool untouched) when the charge falls short. */
    public static boolean pay(ItemStack tool, IEnergyStorage energy, int cost) {
        if (!FeUpkeep.covered(energy.extractEnergy(cost, true), cost)) {
            return false;
        }
        energy.extractEnergy(cost, false);
        tool.setDamageValue(tool.getDamageValue() - 1);
        return true;
    }
}
