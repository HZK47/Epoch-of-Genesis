package org.epochsofgenesis.entity;

import java.util.UUID;
import net.minecraft.core.NonNullList;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.Container;
import net.minecraft.world.ContainerHelper;
import net.minecraft.world.damagesource.DamageSource;
import net.minecraft.world.entity.EntityType;
import net.minecraft.world.entity.PathfinderMob;
import net.minecraft.world.entity.ai.attributes.AttributeSupplier;
import net.minecraft.world.entity.ai.attributes.Attributes;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.Level;

/**
 * Stand-in left in the world when a combat-locked player logs out (PVP-002). It holds a copy of
 * the player's items until it expires; if it is killed it drops them like a player would and the
 * owner is flagged so their own inventory is cleared on the next login. It never moves.
 */
public final class CombatLogBody extends PathfinderMob {
    /** Player inventory size: 36 main + 4 armor + 1 offhand. */
    private static final int SLOTS = 41;

    private UUID owner;
    private long expiresAtTick;
    private NonNullList<ItemStack> items = NonNullList.withSize(SLOTS, ItemStack.EMPTY);

    public CombatLogBody(EntityType<? extends CombatLogBody> type, Level level) {
        super(type, level);
        setPersistenceRequired();
        setNoAi(true);
    }

    public static AttributeSupplier.Builder attributes() {
        return PathfinderMob.createMobAttributes().add(Attributes.MAX_HEALTH, 20.0D);
    }

    /** Copy the player's items; the player's own inventory is left untouched. */
    public void adopt(ServerPlayer player, long expiresAtTick) {
        this.owner = player.getUUID();
        this.expiresAtTick = expiresAtTick;
        this.setCustomName(player.getName());
        this.setCustomNameVisible(true);
        this.setHealth(Math.max(1.0F, player.getHealth()));
        Container inv = player.getInventory();
        for (int i = 0; i < Math.min(items.size(), inv.getContainerSize()); i++) {
            items.set(i, inv.getItem(i).copy());
        }
    }

    public UUID owner() {
        return owner;
    }

    @Override
    public void tick() {
        super.tick();
        if (!level().isClientSide && level().getGameTime() >= expiresAtTick) {
            discard();
        }
    }

    @Override
    public void die(DamageSource source) {
        if (!level().isClientSide && owner != null && level().getServer() != null) {
            CombatLogPunished.get(level().getServer()).add(owner);
        }
        super.die(source);
    }

    @Override
    protected void dropCustomDeathLoot(ServerLevel level, DamageSource source, boolean recentlyHit) {
        super.dropCustomDeathLoot(level, source, recentlyHit);
        for (ItemStack stack : items) {
            if (!stack.isEmpty()) {
                spawnAtLocation(stack);
            }
        }
        items.clear();
    }

    @Override
    public boolean removeWhenFarAway(double distance) {
        return false;
    }

    @Override
    public void addAdditionalSaveData(CompoundTag tag) {
        super.addAdditionalSaveData(tag);
        if (owner != null) {
            tag.putUUID("owner", owner);
        }
        tag.putLong("expires", expiresAtTick);
        ContainerHelper.saveAllItems(tag, items, registryAccess());
    }

    @Override
    public void readAdditionalSaveData(CompoundTag tag) {
        super.readAdditionalSaveData(tag);
        owner = tag.hasUUID("owner") ? tag.getUUID("owner") : null;
        expiresAtTick = tag.getLong("expires");
        items = NonNullList.withSize(SLOTS, ItemStack.EMPTY);
        ContainerHelper.loadAllItems(tag, items, registryAccess());
    }
}
