package org.epochsofgenesis.entity;

import java.util.HashSet;
import java.util.Set;
import java.util.UUID;
import net.minecraft.core.HolderLookup;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.ListTag;
import net.minecraft.nbt.NbtUtils;
import net.minecraft.nbt.Tag;
import net.minecraft.server.MinecraftServer;
import net.minecraft.world.level.saveddata.SavedData;

/** Players whose combat-log body was killed while they were offline (PVP-002). Persisted per world. */
public final class CombatLogPunished extends SavedData {
    private final Set<UUID> killed = new HashSet<>();

    public static CombatLogPunished get(MinecraftServer server) {
        return server.overworld().getDataStorage().computeIfAbsent(
                new SavedData.Factory<>(CombatLogPunished::new, CombatLogPunished::load, null), "cdg_combat_log_killed");
    }

    private static CombatLogPunished load(CompoundTag tag, HolderLookup.Provider registries) {
        CombatLogPunished data = new CombatLogPunished();
        for (Tag t : tag.getList("killed", Tag.TAG_INT_ARRAY)) {
            data.killed.add(NbtUtils.loadUUID(t));
        }
        return data;
    }

    public void add(UUID player) {
        if (killed.add(player)) {
            setDirty();
        }
    }

    /** @return true once, if the player's body was killed since they logged out. */
    public boolean consume(UUID player) {
        boolean had = killed.remove(player);
        if (had) {
            setDirty();
        }
        return had;
    }

    @Override
    public CompoundTag save(CompoundTag tag, HolderLookup.Provider registries) {
        ListTag list = new ListTag();
        for (UUID id : killed) {
            list.add(NbtUtils.createUUID(id));
        }
        tag.put("killed", list);
        return tag;
    }
}
