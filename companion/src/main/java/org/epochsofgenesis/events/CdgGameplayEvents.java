package org.epochsofgenesis.events;

import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.player.Player;
import net.neoforged.bus.api.ICancellableEvent;
import net.neoforged.bus.api.SubscribeEvent;
import net.neoforged.fml.common.EventBusSubscriber;
import net.neoforged.neoforge.common.Tags;
import net.neoforged.neoforge.event.entity.EntityTeleportEvent;
import net.neoforged.neoforge.event.entity.EntityTravelToDimensionEvent;
import net.neoforged.neoforge.event.entity.living.LivingHealEvent;
import net.neoforged.neoforge.event.entity.living.LivingIncomingDamageEvent;
import net.neoforged.neoforge.event.entity.player.PlayerEvent;
import net.neoforged.neoforge.event.server.ServerStartingEvent;
import net.neoforged.neoforge.event.server.ServerStoppedEvent;
import org.epochsofgenesis.bootstrap.CdgCore;
import org.epochsofgenesis.combat.CombatCaps;
import org.epochsofgenesis.combat.HealBudget;
import org.epochsofgenesis.config.CdgServerConfig;
import org.epochsofgenesis.travel.CombatLock;

/**
 * Thin NeoForge adapter over the pure combat and travel models (TRV-006, CAP-002). Decision logic
 * lives in {@link CombatCaps} and {@link CombatLock}; this class only translates events. State is
 * created on server start from the loaded config and dropped on stop. Runtime behavior is
 * unverified: only compiled so far.
 */
@EventBusSubscriber(modid = CdgCore.MOD_ID)
public final class CdgGameplayEvents {
    private static volatile CombatCaps caps;
    private static volatile CombatLock lock;
    private static volatile HealBudget heals;

    private CdgGameplayEvents() {}

    @SubscribeEvent
    public static void onServerStarting(ServerStartingEvent event) {
        CdgServerConfig cfg = CdgServerConfig.get();
        caps = new CombatCaps(cfg.combatCapsConfig());
        lock = new CombatLock(cfg.combatLockConfig());
        heals = new HealBudget(caps);
    }

    @SubscribeEvent
    public static void onServerStopped(ServerStoppedEvent event) {
        caps = null;
        lock = null;
        heals = null;
    }

    @SubscribeEvent
    public static void onIncomingDamage(LivingIncomingDamageEvent event) {
        CombatCaps c = caps;
        CombatLock l = lock;
        if (c == null || l == null) {
            return;
        }
        event.setAmount((float) c.clampDamage(event.getAmount()));
        if (event.getEntity() instanceof ServerPlayer victim && isPlayerOrBoss(event.getSource().getEntity())) {
            l.onPlayerOrBossDamage(victim.getUUID(), victim.level().getGameTime());
        }
    }

    /** CAP-007. Lifeline revives set health directly and never raise this event. */
    @SubscribeEvent
    public static void onHeal(LivingHealEvent event) {
        HealBudget h = heals;
        LivingEntity entity = event.getEntity();
        if (h == null || entity.level().isClientSide()) {
            return;
        }
        float allowed = (float) h.apply(entity.getUUID(), event.getAmount(), entity.getMaxHealth(),
                entity.level().getGameTime());
        if (allowed <= 0.0F) {
            event.setCanceled(true);
        } else {
            event.setAmount(allowed);
        }
    }

    @SubscribeEvent
    public static void onTeleport(EntityTeleportEvent event) {
        CombatLock l = lock;
        if (l == null || !(event.getEntity() instanceof ServerPlayer player)) {
            return;
        }
        double distance = event.getTarget().distanceTo(event.getPrev());
        long now = player.level().getGameTime();
        CombatLock.Verdict verdict = l.evaluate(player.getUUID(), distance, false, now);
        if (verdict == CombatLock.Verdict.ALLOWED) {
            l.commitMobility(player.getUUID(), distance, false, now);
        } else if (event instanceof ICancellableEvent cancellable) {
            cancellable.setCanceled(true);
        }
    }

    @SubscribeEvent
    public static void onDimensionTravel(EntityTravelToDimensionEvent event) {
        CombatLock l = lock;
        if (l == null || !(event.getEntity() instanceof ServerPlayer player)) {
            return;
        }
        long now = player.level().getGameTime();
        if (l.evaluate(player.getUUID(), 0.0D, true, now) != CombatLock.Verdict.ALLOWED) {
            event.setCanceled(true);
        }
    }

    @SubscribeEvent
    public static void onLogout(PlayerEvent.PlayerLoggedOutEvent event) {
        CombatLock l = lock;
        if (l != null) {
            l.forget(event.getEntity().getUUID());
        }
        HealBudget h = heals;
        if (h != null) {
            h.forget(event.getEntity().getUUID());
        }
    }

    private static boolean isPlayerOrBoss(net.minecraft.world.entity.Entity attacker) {
        return attacker instanceof Player
                || (attacker instanceof LivingEntity && attacker.getType().is(Tags.EntityTypes.BOSSES));
    }
}
