package org.epochsofgenesis.events;

import net.minecraft.core.BlockPos;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.damagesource.DamageTypes;
import net.neoforged.bus.api.EventPriority;
import net.neoforged.bus.api.SubscribeEvent;
import net.neoforged.fml.common.EventBusSubscriber;
import net.neoforged.neoforge.event.entity.living.LivingIncomingDamageEvent;
import net.neoforged.neoforge.event.tick.PlayerTickEvent;
import org.epochsofgenesis.bootstrap.CdgCore;
import org.epochsofgenesis.combat.UtilityGadget;
import org.epochsofgenesis.combat.VoidTetherRules;

/**
 * Void Tether (GAD-006). While one is worn on the belt, the last safe standing spot is remembered once a second,
 * and a void fall or a quiet drop below 15% health is cancelled and returns the player there (100k FE, 60 Heat).
 */
@EventBusSubscriber(modid = CdgCore.MOD_ID)
public final class VoidTetherEvents {
    static final String WORN_KEY = "cdg_tether_worn";
    static final String SPOT_KEY = "cdg_tether_spot";
    static final String LAST_USE_KEY = "cdg_tether_used";
    static final String LAST_COMBAT_KEY = "cdg_tether_combat";
    private static final long NEVER = -1_000_000L;

    private VoidTetherEvents() {}

    /** Set once a second by {@link GadgetSync}; reading it keeps the event paths free of Curios classes. */
    private static boolean wearing(ServerPlayer player) {
        return player.getPersistentData().getBoolean(WORN_KEY);
    }

    /** Records where the player last stood safely. */
    @SubscribeEvent
    public static void onTick(PlayerTickEvent.Post event) {
        if (!(event.getEntity() instanceof ServerPlayer player) || player.tickCount % 20 != 0) {
            return;
        }
        if (player.onGround() && !player.isInLava() && !player.isInWater() && player.getY() > player.level().getMinBuildHeight()
                && wearing(player)) {
            CompoundTag spot = new CompoundTag();
            spot.putString("dim", player.level().dimension().location().toString());
            spot.putInt("x", player.getBlockX());
            spot.putInt("y", player.getBlockY());
            spot.putInt("z", player.getBlockZ());
            player.getPersistentData().put(SPOT_KEY, spot);
        }
    }

    @SubscribeEvent(priority = EventPriority.HIGH)
    public static void onDamage(LivingIncomingDamageEvent event) {
        if (!(event.getEntity() instanceof ServerPlayer player) || event.isCanceled()) {
            return;
        }
        boolean combat = event.getSource().getEntity() != null;
        boolean voidDamage = event.getSource().is(DamageTypes.FELL_OUT_OF_WORLD);
        CompoundTag data = player.getPersistentData();
        long now = player.level().getGameTime();
        long lastCombat = data.contains(LAST_COMBAT_KEY) ? data.getLong(LAST_COMBAT_KEY) : NEVER;
        if (combat) {
            data.putLong(LAST_COMBAT_KEY, now);
        }
        double after = player.getHealth() - event.getAmount();
        if (tryTether(player, voidDamage, combat, after, lastCombat, wearing(player))) {
            event.setCanceled(true);
        }
    }

    /** Applies the tether if the rules, the belt and the cells allow it; returns true if the damage should be cancelled. */
    public static boolean tryTether(ServerPlayer player, boolean voidDamage, boolean combat, double healthAfter,
            long lastCombat, boolean worn) {
        if (!worn) {
            return false;
        }
        CompoundTag data = player.getPersistentData();
        long now = player.level().getGameTime();
        long lastUse = data.contains(LAST_USE_KEY) ? data.getLong(LAST_USE_KEY) : NEVER;
        var trigger = VoidTetherRules.decide(voidDamage, combat, healthAfter, player.getMaxHealth(), now, lastCombat, lastUse);
        if (trigger == VoidTetherRules.Trigger.NONE || !CdgGameplayEvents.fireUtility(player, UtilityGadget.VOID_TETHER)) {
            return false;
        }
        data.putLong(LAST_USE_KEY, now);
        BlockPos target = safeSpot(player);
        player.fallDistance = 0.0F;
        player.teleportTo(target.getX() + 0.5D, target.getY(), target.getZ() + 0.5D);
        player.setDeltaMovement(0.0D, 0.0D, 0.0D);
        player.displayClientMessage(Component.translatable("cdg.tether.used"), true);
        return true;
    }

    private static BlockPos safeSpot(ServerPlayer player) {
        CompoundTag spot = player.getPersistentData().getCompound(SPOT_KEY);
        if (!spot.isEmpty() && spot.getString("dim").equals(player.level().dimension().location().toString())) {
            return new BlockPos(spot.getInt("x"), spot.getInt("y"), spot.getInt("z"));
        }
        return ((ServerLevel) player.level()).getSharedSpawnPos();
    }
}
