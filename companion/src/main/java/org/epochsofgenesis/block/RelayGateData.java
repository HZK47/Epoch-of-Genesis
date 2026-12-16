package org.epochsofgenesis.block;

import java.util.ArrayList;
import java.util.List;
import net.minecraft.core.BlockPos;
import net.minecraft.core.HolderLookup;
import net.minecraft.core.registries.Registries;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.ListTag;
import net.minecraft.nbt.NbtUtils;
import net.minecraft.nbt.Tag;
import net.minecraft.resources.ResourceKey;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.MinecraftServer;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.saveddata.SavedData;

/** Every placed Relay Gate in the world, in placement order (TRV-004). */
public final class RelayGateData extends SavedData {
    public record Gate(ResourceKey<Level> dimension, BlockPos pos) {}

    private final List<Gate> gates = new ArrayList<>();

    public static RelayGateData get(MinecraftServer server) {
        return server.overworld().getDataStorage().computeIfAbsent(
                new SavedData.Factory<>(RelayGateData::new, RelayGateData::load, null), "cdg_relay_gates");
    }

    private static RelayGateData load(CompoundTag tag, HolderLookup.Provider registries) {
        RelayGateData data = new RelayGateData();
        for (Tag entry : tag.getList("gates", Tag.TAG_COMPOUND)) {
            CompoundTag c = (CompoundTag) entry;
            ResourceKey<Level> dim = ResourceKey.create(Registries.DIMENSION, ResourceLocation.parse(c.getString("dim")));
            data.gates.add(new Gate(dim, NbtUtils.readBlockPos(c, "pos").orElse(BlockPos.ZERO)));
        }
        return data;
    }

    public List<Gate> gates() {
        return List.copyOf(gates);
    }

    public void add(Gate gate) {
        if (!gates.contains(gate)) {
            gates.add(gate);
            setDirty();
        }
    }

    public void remove(Gate gate) {
        if (gates.remove(gate)) {
            setDirty();
        }
    }

    @Override
    public CompoundTag save(CompoundTag tag, HolderLookup.Provider registries) {
        ListTag list = new ListTag();
        for (Gate gate : gates) {
            CompoundTag c = new CompoundTag();
            c.putString("dim", gate.dimension().location().toString());
            c.put("pos", NbtUtils.writeBlockPos(gate.pos()));
            list.add(c);
        }
        tag.put("gates", list);
        return tag;
    }
}
