package org.epochsofgenesis.block;

import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.core.HolderLookup;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.level.block.state.BlockState;
import net.neoforged.neoforge.capabilities.Capabilities;
import net.neoforged.neoforge.energy.IEnergyStorage;

/** Arcane Dynamo (ENG-003): pulls Ars Nouveau Source from neighbours once a second and gives out FE. */
public final class ArcaneDynamoBlockEntity extends BlockEntity {
    private int stored;
    private final IEnergyStorage energy = new IEnergyStorage() {
        @Override public int receiveEnergy(int toReceive, boolean simulate) { return 0; }
        @Override public int extractEnergy(int toExtract, boolean simulate) {
            int given = Math.max(0, Math.min(toExtract, stored));
            if (!simulate && given > 0) {
                stored -= given;
                setChanged();
            }
            return given;
        }
        @Override public int getEnergyStored() { return stored; }
        @Override public int getMaxEnergyStored() { return ArcaneDynamoRules.CAPACITY_FE; }
        @Override public boolean canExtract() { return true; }
        @Override public boolean canReceive() { return false; }
    };

    public ArcaneDynamoBlockEntity(BlockPos pos, BlockState state) {
        super(ArcaneDynamoBlocks.ARCANE_DYNAMO_ENTITY.get(), pos, state);
    }

    public IEnergyStorage energy() {
        return energy;
    }

    public int stored() {
        return stored;
    }

    /** Converts Source from one provider into FE; returns the Source taken. */
    public int pullFrom(SourceProvider provider) {
        int wanted = ArcaneDynamoRules.sourceToPull(stored);
        if (wanted <= 0) {
            return 0;
        }
        int taken = Math.max(0, Math.min(wanted, provider.extract(wanted)));
        if (taken > 0) {
            stored = Math.min(ArcaneDynamoRules.CAPACITY_FE, stored + ArcaneDynamoRules.feFor(taken));
            setChanged();
        }
        return taken;
    }

    /** Offers stored FE to every neighbouring acceptor, up to the per-tick output limit. */
    public void pushEnergy(Level level) {
        int budget = Math.min(stored, ArcaneDynamoRules.OUTPUT_PER_TICK);
        for (Direction side : Direction.values()) {
            if (budget <= 0) {
                return;
            }
            IEnergyStorage target = level.getCapability(Capabilities.EnergyStorage.BLOCK,
                    worldPosition.relative(side), side.getOpposite());
            if (target != null && target.canReceive()) {
                int accepted = target.receiveEnergy(budget, false);
                stored -= accepted;
                budget -= accepted;
                if (accepted > 0) {
                    setChanged();
                }
            }
        }
    }

    public static void serverTick(Level level, BlockPos pos, BlockState state, ArcaneDynamoBlockEntity dynamo) {
        if (level.getGameTime() % ArcaneDynamoRules.PULL_INTERVAL_TICKS == 0L) {
            for (Direction side : Direction.values()) {
                SourceProvider provider = ArsSourceBridge.find(level, pos.relative(side), side.getOpposite());
                if (provider != null) {
                    dynamo.pullFrom(provider);
                }
            }
        }
        if (dynamo.stored > 0) {
            dynamo.pushEnergy(level);
        }
    }

    @Override
    protected void saveAdditional(CompoundTag tag, HolderLookup.Provider registries) {
        super.saveAdditional(tag, registries);
        tag.putInt("energy", stored);
    }

    @Override
    protected void loadAdditional(CompoundTag tag, HolderLookup.Provider registries) {
        super.loadAdditional(tag, registries);
        stored = Math.max(0, Math.min(tag.getInt("energy"), ArcaneDynamoRules.CAPACITY_FE));
    }
}
