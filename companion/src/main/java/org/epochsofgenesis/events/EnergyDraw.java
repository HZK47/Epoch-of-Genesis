package org.epochsofgenesis.events;

import java.util.List;
import net.minecraft.world.item.ItemStack;
import net.neoforged.neoforge.capabilities.Capabilities;
import net.neoforged.neoforge.energy.IEnergyStorage;

/** Reads and draws FE from worn stacks through the standard item energy capability (GAD-004). */
public final class EnergyDraw {
    private EnergyDraw() {}

    /** Total FE the given worn stacks could give right now. */
    public static long available(List<ItemStack> worn) {
        long total = 0L;
        for (ItemStack stack : worn) {
            IEnergyStorage energy = stack.isEmpty() ? null : stack.getCapability(Capabilities.EnergyStorage.ITEM);
            if (energy != null && energy.canExtract()) {
                total += energy.extractEnergy(Integer.MAX_VALUE, true);
            }
        }
        return total;
    }

    /** Adds up to {@code fe} to the stacks in order; returns what was actually stored. */
    public static long fill(List<ItemStack> worn, long fe) {
        long remaining = fe;
        for (ItemStack stack : worn) {
            if (remaining <= 0L) {
                break;
            }
            IEnergyStorage energy = stack.isEmpty() ? null : stack.getCapability(Capabilities.EnergyStorage.ITEM);
            if (energy == null || !energy.canReceive()) {
                continue;
            }
            int stored = energy.receiveEnergy((int) Math.min(remaining, Integer.MAX_VALUE), false);
            remaining -= Math.max(0, stored);
        }
        return fe - remaining;
    }

    /** Draws up to {@code fe} from the stacks in order; returns what was actually drawn. */
    public static long draw(List<ItemStack> worn, long fe) {
        long remaining = fe;
        for (ItemStack stack : worn) {
            if (remaining <= 0L) {
                break;
            }
            IEnergyStorage energy = stack.isEmpty() ? null : stack.getCapability(Capabilities.EnergyStorage.ITEM);
            if (energy == null || !energy.canExtract()) {
                continue;
            }
            while (remaining > 0L) {
                int taken = energy.extractEnergy((int) Math.min(remaining, Integer.MAX_VALUE), false);
                if (taken <= 0) {
                    break;
                }
                remaining -= taken;
            }
        }
        return fe - remaining;
    }
}
