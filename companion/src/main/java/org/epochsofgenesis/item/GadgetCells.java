package org.epochsofgenesis.item;

import com.mojang.serialization.Codec;
import net.minecraft.core.component.DataComponentType;
import net.minecraft.core.registries.Registries;
import net.minecraft.network.codec.ByteBufCodecs;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Rarity;
import net.neoforged.bus.api.IEventBus;
import net.neoforged.neoforge.capabilities.Capabilities;
import net.neoforged.neoforge.capabilities.RegisterCapabilitiesEvent;
import net.neoforged.neoforge.energy.IEnergyStorage;
import net.neoforged.neoforge.registries.DeferredHolder;
import net.neoforged.neoforge.registries.DeferredItem;
import net.neoforged.neoforge.registries.DeferredRegister;

/**
 * Gadget Cell (GAD-004): a worn FE battery that defence gadgets draw from. The capacity is an agent
 * proposal (the spec says battery capacities are to be set in balance): 2,000,000,000 FE, the most an
 * integer-based {@link IEnergyStorage} can hold. Charging through Powah, Mekanism chargers or Flux
 * Networks uses the standard item energy capability registered here.
 */
public final class GadgetCells {
    public static final int CAPACITY_FE = 2_000_000_000;

    public static final DeferredRegister<DataComponentType<?>> COMPONENTS =
            DeferredRegister.create(Registries.DATA_COMPONENT_TYPE, "cdg");

    public static final DeferredHolder<DataComponentType<?>, DataComponentType<Integer>> ENERGY =
            COMPONENTS.register("energy", () -> DataComponentType.<Integer>builder()
                    .persistent(Codec.intRange(0, CAPACITY_FE))
                    .networkSynchronized(ByteBufCodecs.VAR_INT)
                    .build());

    public static final DeferredItem<Item> GADGET_CELL = GadgetItems.ITEMS.registerSimpleItem(
            "gadget_cell", new Item.Properties().stacksTo(1).rarity(Rarity.RARE));

    private GadgetCells() {}

    public static void register(IEventBus modBus) {
        COMPONENTS.register(modBus);
        modBus.addListener(GadgetCells::registerCapabilities);
    }

    private static void registerCapabilities(RegisterCapabilitiesEvent event) {
        event.registerItem(Capabilities.EnergyStorage.ITEM, (stack, context) -> new CellEnergy(stack, CAPACITY_FE), GADGET_CELL.get());
        for (var suit : HazardSuits.all()) {
            event.registerItem(Capabilities.EnergyStorage.ITEM, (stack, context) -> new CellEnergy(stack, HazardSuitItem.CAPACITY_FE), suit.get());
        }
    }

    /** Energy view of a cell stack, stored in the {@code cdg:energy} data component. */
    static final class CellEnergy implements IEnergyStorage {
        private final ItemStack stack;
        private final int capacity;

        CellEnergy(ItemStack stack, int capacity) {
            this.stack = stack;
            this.capacity = capacity;
        }

        @Override
        public int receiveEnergy(int toReceive, boolean simulate) {
            int stored = getEnergyStored();
            int accepted = Math.max(0, Math.min(toReceive, capacity - stored));
            if (!simulate && accepted > 0) {
                stack.set(ENERGY.get(), stored + accepted);
            }
            return accepted;
        }

        @Override
        public int extractEnergy(int toExtract, boolean simulate) {
            int stored = getEnergyStored();
            int taken = Math.max(0, Math.min(toExtract, stored));
            if (!simulate && taken > 0) {
                stack.set(ENERGY.get(), stored - taken);
            }
            return taken;
        }

        @Override
        public int getEnergyStored() {
            return stack.getOrDefault(ENERGY.get(), 0);
        }

        @Override
        public int getMaxEnergyStored() {
            return capacity;
        }

        @Override
        public boolean canExtract() {
            return true;
        }

        @Override
        public boolean canReceive() {
            return true;
        }
    }
}
