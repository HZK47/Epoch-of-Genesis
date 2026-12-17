package org.epochsofgenesis.block;

import net.minecraft.core.BlockPos;
import net.minecraft.core.HolderLookup;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.level.ChunkPos;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.level.block.state.BlockState;
import net.neoforged.neoforge.energy.IEnergyStorage;

/** FE buffer and chunk-forcing state of a Chrono Anchor (ITM-001). */
public final class ChronoAnchorBlockEntity extends BlockEntity {
    private int stored;
    private long activeUntil;
    private final IEnergyStorage energy = new IEnergyStorage() {
        @Override public int receiveEnergy(int toReceive, boolean simulate) {
            int accepted = Math.max(0, Math.min(toReceive, ChronoAnchorRules.CAPACITY_FE - stored));
            if (!simulate && accepted > 0) {
                stored += accepted;
                setChanged();
            }
            return accepted;
        }
        @Override public int extractEnergy(int toExtract, boolean simulate) { return 0; }
        @Override public int getEnergyStored() { return stored; }
        @Override public int getMaxEnergyStored() { return ChronoAnchorRules.CAPACITY_FE; }
        @Override public boolean canExtract() { return false; }
        @Override public boolean canReceive() { return true; }
    };

    public ChronoAnchorBlockEntity(BlockPos pos, BlockState state) {
        super(ChronoAnchorBlocks.CHRONO_ANCHOR_ENTITY.get(), pos, state);
    }

    public IEnergyStorage energy() {
        return energy;
    }

    public int stored() {
        return stored;
    }

    public long activeUntil() {
        return activeUntil;
    }

    /** Pays the cost and forces the anchor's chunk; returns false if it cannot start. */
    public boolean activate(ServerLevel level) {
        long now = level.getGameTime();
        if (!ChronoAnchorRules.canActivate(ChronoAnchorRules.isActive(activeUntil, now), stored)) {
            return false;
        }
        stored -= ChronoAnchorRules.COST_FE;
        activeUntil = ChronoAnchorRules.newExpiry(now);
        force(level, true);
        setChanged();
        return true;
    }

    private void force(ServerLevel level, boolean forced) {
        ChunkPos chunk = new ChunkPos(worldPosition);
        level.setChunkForced(chunk.x, chunk.z, forced);
    }

    /** Releases the chunk when the hour is over; also re-forces it after a restart while still active. */
    public static void serverTick(Level level, BlockPos pos, BlockState state, ChronoAnchorBlockEntity anchor) {
        if (!(level instanceof ServerLevel server) || anchor.activeUntil == 0L
                || server.getGameTime() % ChronoAnchorRules.CHECK_INTERVAL_TICKS != 0) {
            return;
        }
        if (ChronoAnchorRules.isActive(anchor.activeUntil, server.getGameTime())) {
            anchor.force(server, true);
        } else {
            anchor.force(server, false);
            anchor.activeUntil = 0L;
            anchor.setChanged();
        }
    }

    @Override
    public void setRemoved() {
        if (level instanceof ServerLevel server && activeUntil != 0L) {
            force(server, false);
        }
        super.setRemoved();
    }

    @Override
    protected void saveAdditional(CompoundTag tag, HolderLookup.Provider registries) {
        super.saveAdditional(tag, registries);
        tag.putInt("energy", stored);
        tag.putLong("active_until", activeUntil);
    }

    @Override
    protected void loadAdditional(CompoundTag tag, HolderLookup.Provider registries) {
        super.loadAdditional(tag, registries);
        stored = Math.max(0, Math.min(tag.getInt("energy"), ChronoAnchorRules.CAPACITY_FE));
        activeUntil = Math.max(0L, tag.getLong("active_until"));
    }
}
