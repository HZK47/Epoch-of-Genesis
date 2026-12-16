package org.epochsofgenesis.progression;

import net.minecraft.core.HolderLookup;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.server.MinecraftServer;
import net.minecraft.world.level.saveddata.SavedData;

/** The world's current era, saved with the overworld (agent default AD-013: one era per world). */
public final class EraData extends SavedData {
    private static final String NAME = "cdg_era";
    private int era = EraRules.FIRST;

    public static EraData get(MinecraftServer server) {
        return server.overworld().getDataStorage().computeIfAbsent(
                new SavedData.Factory<>(EraData::new, EraData::load, null), NAME);
    }

    private static EraData load(CompoundTag tag, HolderLookup.Provider registries) {
        EraData data = new EraData();
        data.era = EraRules.clamp(tag.getInt("era"));
        return data;
    }

    public int era() {
        return era;
    }

    /** Administrator override: any valid era, up or down. */
    public void set(int value) {
        era = EraRules.clamp(value);
        setDirty();
    }

    /** A gate was passed: raises the era, never lowers it. */
    public void advanceTo(int value) {
        int next = EraRules.advance(era, value);
        if (next != era) {
            era = next;
            setDirty();
        }
    }

    @Override
    public CompoundTag save(CompoundTag tag, HolderLookup.Provider registries) {
        tag.putInt("era", era);
        return tag;
    }
}
