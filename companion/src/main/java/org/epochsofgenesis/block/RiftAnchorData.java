package org.epochsofgenesis.block;

import java.util.HashMap;
import java.util.Map;
import java.util.Optional;
import java.util.UUID;
import net.minecraft.core.BlockPos;
import net.minecraft.core.HolderLookup;
import net.minecraft.core.registries.Registries;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.NbtUtils;
import net.minecraft.resources.ResourceKey;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.MinecraftServer;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.saveddata.SavedData;

/** One Rift Anchor per player (TRV-005): owner to anchor position. */
public final class RiftAnchorData extends SavedData {
    public record Anchor(ResourceKey<Level> dimension, BlockPos pos) {}

    private final Map<UUID, Anchor> anchors = new HashMap<>();

    public static RiftAnchorData get(MinecraftServer server) {
        return server.overworld().getDataStorage().computeIfAbsent(
                new SavedData.Factory<>(RiftAnchorData::new, RiftAnchorData::load, null), "cdg_rift_anchors");
    }

    private static RiftAnchorData load(CompoundTag tag, HolderLookup.Provider registries) {
        RiftAnchorData data = new RiftAnchorData();
        CompoundTag all = tag.getCompound("anchors");
        for (String key : all.getAllKeys()) {
            CompoundTag c = all.getCompound(key);
            ResourceKey<Level> dim = ResourceKey.create(Registries.DIMENSION, ResourceLocation.parse(c.getString("dim")));
            data.anchors.put(UUID.fromString(key), new Anchor(dim, NbtUtils.readBlockPos(c, "pos").orElse(BlockPos.ZERO)));
        }
        return data;
    }

    public Optional<Anchor> of(UUID owner) {
        return Optional.ofNullable(anchors.get(owner));
    }

    public boolean has(UUID owner) {
        return anchors.containsKey(owner);
    }

    public void put(UUID owner, Anchor anchor) {
        anchors.put(owner, anchor);
        setDirty();
    }

    /** Removes the owner's anchor only if it is the given one. */
    public void remove(Anchor anchor) {
        if (anchors.values().removeIf(a -> a.equals(anchor))) {
            setDirty();
        }
    }

    @Override
    public CompoundTag save(CompoundTag tag, HolderLookup.Provider registries) {
        CompoundTag all = new CompoundTag();
        anchors.forEach((owner, anchor) -> {
            CompoundTag c = new CompoundTag();
            c.putString("dim", anchor.dimension().location().toString());
            c.put("pos", NbtUtils.writeBlockPos(anchor.pos()));
            all.put(owner.toString(), c);
        });
        tag.put("anchors", all);
        return tag;
    }
}
