package org.epochsofgenesis.block;

import net.minecraft.core.BlockPos;
import net.minecraft.core.HolderLookup;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.level.block.state.BlockState;
import net.neoforged.neoforge.energy.IEnergyStorage;

/** FE buffer of a Relay Gate: 10 MFE, charged through the standard energy capability. */
public final class RelayGateBlockEntity extends BlockEntity {
    public static final int CAPACITY_FE = 10_000_000;
    private int stored;
    private int selected = -1;
    private final IEnergyStorage energy = new IEnergyStorage() {
        @Override
        public int receiveEnergy(int toReceive, boolean simulate) {
            int accepted = Math.max(0, Math.min(toReceive, CAPACITY_FE - stored));
            if (!simulate && accepted > 0) {
                stored += accepted;
                setChanged();
            }
            return accepted;
        }

        @Override
        public int extractEnergy(int toExtract, boolean simulate) {
            int taken = Math.max(0, Math.min(toExtract, stored));
            if (!simulate && taken > 0) {
                stored -= taken;
                setChanged();
            }
            return taken;
        }

        @Override
        public int getEnergyStored() {
            return stored;
        }

        @Override
        public int getMaxEnergyStored() {
            return CAPACITY_FE;
        }

        @Override
        public boolean canExtract() {
            return true;
        }

        @Override
        public boolean canReceive() {
            return true;
        }
    };

    public RelayGateBlockEntity(BlockPos pos, BlockState state) {
        super(RelayBlocks.RELAY_ENTITY.get(), pos, state);
    }

    /** Index of the chosen destination in the world's gate list, or -1 for "the next gate". */
    public int selected() {
        return selected;
    }

    public void select(int index) {
        selected = index;
        setChanged();
    }

    public IEnergyStorage energy() {
        return energy;
    }

    @Override
    protected void saveAdditional(CompoundTag tag, HolderLookup.Provider registries) {
        super.saveAdditional(tag, registries);
        tag.putInt("energy", stored);
        tag.putInt("selected", selected);
    }

    @Override
    protected void loadAdditional(CompoundTag tag, HolderLookup.Provider registries) {
        super.loadAdditional(tag, registries);
        stored = Math.max(0, Math.min(tag.getInt("energy"), CAPACITY_FE));
        selected = tag.contains("selected") ? tag.getInt("selected") : -1;
    }
}
