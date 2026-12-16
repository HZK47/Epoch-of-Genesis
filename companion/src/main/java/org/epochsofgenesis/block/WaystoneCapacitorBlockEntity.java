package org.epochsofgenesis.block;

import net.minecraft.core.BlockPos;
import net.minecraft.core.HolderLookup;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.level.block.state.BlockState;
import net.neoforged.neoforge.energy.IEnergyStorage;

/** Holds the FE of a Waystone Capacitor (TRV-003): 1 MFE, exposed through the standard energy capability. */
public final class WaystoneCapacitorBlockEntity extends BlockEntity {
    public static final int CAPACITY_FE = 1_000_000;

    private int stored;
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

    public WaystoneCapacitorBlockEntity(BlockPos pos, BlockState state) {
        super(CapacitorBlocks.CAPACITOR_ENTITY.get(), pos, state);
    }

    public IEnergyStorage energy() {
        return energy;
    }

    @Override
    protected void saveAdditional(CompoundTag tag, HolderLookup.Provider registries) {
        super.saveAdditional(tag, registries);
        tag.putInt("energy", stored);
    }

    @Override
    protected void loadAdditional(CompoundTag tag, HolderLookup.Provider registries) {
        super.loadAdditional(tag, registries);
        stored = Math.max(0, Math.min(tag.getInt("energy"), CAPACITY_FE));
    }
}
