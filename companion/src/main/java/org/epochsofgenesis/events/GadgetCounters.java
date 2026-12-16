package org.epochsofgenesis.events;

import java.util.List;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.AxeItem;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.phys.AABB;
import net.neoforged.neoforge.capabilities.Capabilities;
import net.neoforged.neoforge.energy.IEnergyStorage;

/**
 * Counters to gadgets (GAD-007): the EMP Charge drains 25% of every gadget battery within 6 blocks and
 * each axe hit drains 2% of the target's battery. Percentages are of the cell's capacity, not of its
 * current charge (agent default; the spec does not say). The Disruptor is not built.
 */
public final class GadgetCounters {
    public static final double EMP_FRACTION = 0.25D;
    public static final double EMP_RADIUS_BLOCKS = 6.0D;
    public static final double AXE_FRACTION = 0.02D;

    private GadgetCounters() {}

    /** Removes {@code fraction} of each stack's capacity (at most what it holds); returns FE removed. */
    public static long drainFraction(List<ItemStack> worn, double fraction) {
        if (!(fraction >= 0.0D) || fraction > 1.0D) {
            throw new IllegalArgumentException("fraction must be within [0, 1]");
        }
        long total = 0L;
        for (ItemStack stack : worn) {
            IEnergyStorage energy = stack.isEmpty() ? null : stack.getCapability(Capabilities.EnergyStorage.ITEM);
            if (energy == null || !energy.canExtract()) {
                continue;
            }
            int want = (int) Math.min(Integer.MAX_VALUE, Math.round(energy.getMaxEnergyStored() * fraction));
            total += energy.extractEnergy(want, false);
        }
        return total;
    }

    /** EMP burst around {@code origin}'s owner: every other player's worn cells lose 25%. Returns players hit. */
    public static int emp(ServerPlayer user) {
        ServerLevel level = user.serverLevel();
        AABB area = user.getBoundingBox().inflate(EMP_RADIUS_BLOCKS);
        int hit = 0;
        for (ServerPlayer other : level.getEntitiesOfClass(ServerPlayer.class, area, p -> p != user
                && p.distanceToSqr(user) <= EMP_RADIUS_BLOCKS * EMP_RADIUS_BLOCKS)) {
            if (drainFraction(CdgGameplayEvents.wornCells(other), EMP_FRACTION) > 0L) {
                hit++;
            }
        }
        return hit;
    }

    /** An axe hit on a player drains 2% of that player's worn cells. */
    static void axeHit(Player attacker, ServerPlayer target) {
        if (attacker.getMainHandItem().getItem() instanceof AxeItem) {
            drainFraction(CdgGameplayEvents.wornCells(target), AXE_FRACTION);
        }
    }
}
