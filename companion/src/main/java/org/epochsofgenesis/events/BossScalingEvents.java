package org.epochsofgenesis.events;

import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.ai.attributes.AttributeInstance;
import net.minecraft.world.entity.ai.attributes.AttributeModifier;
import net.minecraft.world.entity.ai.attributes.Attributes;
import net.neoforged.bus.api.SubscribeEvent;
import net.neoforged.fml.common.EventBusSubscriber;
import net.neoforged.neoforge.common.Tags;
import net.neoforged.neoforge.event.entity.EntityJoinLevelEvent;
import net.neoforged.neoforge.event.entity.living.LivingDropsEvent;
import net.neoforged.neoforge.event.entity.living.LivingIncomingDamageEvent;
import org.epochsofgenesis.bootstrap.CdgCore;
import org.epochsofgenesis.combat.AssistedMode;
import org.epochsofgenesis.combat.BossScaling;

/**
 * Boss health scaling adapter (BOS-002). Entities in the {@code c:bosses} entity tag get a max-health
 * modifier worth {@link BossScaling#healthMultiplier} for the players within {@link #RADIUS_BLOCKS},
 * evaluated when the boss joins the level and refreshed when a player hits it (at most once per
 * {@link #REFRESH_TICKS}). The health ratio is preserved when the modifier changes.
 */
@EventBusSubscriber(modid = CdgCore.MOD_ID)
public final class BossScalingEvents {
    public static final double RADIUS_BLOCKS = 64.0D;
    public static final long REFRESH_TICKS = 40L;
    public static final ResourceLocation MODIFIER_ID = ResourceLocation.fromNamespaceAndPath(CdgCore.MOD_ID, "boss_scaling");
    private static final String LAST_REFRESH_KEY = "cdg_boss_scaled_tick";
    /** Set on a boss that fights in Assisted mode (BOS-001). */
    public static final String ASSISTED_KEY = "cdg_boss_assisted";
    /** Game tick of the first player hit on a boss; the Accord Sigil window counts from it. */
    public static final String FIGHT_START_KEY = "cdg_boss_fight_start";
    private static final BossScaling SCALING = new BossScaling(BossScaling.Config.DEFAULTS);

    private BossScalingEvents() {}

    @SubscribeEvent
    public static void onJoin(EntityJoinLevelEvent event) {
        if (event.getLevel() instanceof ServerLevel level && event.getEntity() instanceof LivingEntity boss && isBoss(boss)) {
            refresh(level, boss, true);
        }
    }

    @SubscribeEvent
    public static void onHit(LivingIncomingDamageEvent event) {
        LivingEntity boss = event.getEntity();
        if (boss.level() instanceof ServerLevel level && isBoss(boss) && event.getSource().getEntity() instanceof ServerPlayer) {
            if (!boss.getPersistentData().contains(FIGHT_START_KEY)) {
                boss.getPersistentData().putLong(FIGHT_START_KEY, level.getGameTime());
            }
            refresh(level, boss, false);
        }
        if (event.getSource().getEntity() instanceof LivingEntity attacker && isAssisted(attacker) && boss instanceof ServerPlayer) {
            event.setAmount((float) AssistedMode.scaledBossDamage(event.getAmount()));
        }
    }

    /** Item tags the Assisted rewards rules use; both are empty until the pack defines its progression items and trophies. */
    public static final net.minecraft.tags.TagKey<net.minecraft.world.item.Item> PROGRESSION_ITEMS = net.minecraft.tags.TagKey.create(
            net.minecraft.core.registries.Registries.ITEM, ResourceLocation.fromNamespaceAndPath(CdgCore.MOD_ID, "boss_progression_items"));
    public static final net.minecraft.tags.TagKey<net.minecraft.world.item.Item> TROPHIES = net.minecraft.tags.TagKey.create(
            net.minecraft.core.registries.Registries.ITEM, ResourceLocation.fromNamespaceAndPath(CdgCore.MOD_ID, "boss_trophies"));

    /** An assisted boss drops half its loot, never a trophy, and always its progression item (BOS-001). */
    @SubscribeEvent
    public static void onDrops(LivingDropsEvent event) {
        if (!isAssisted(event.getEntity())) {
            return;
        }
        event.getDrops().removeIf(drop -> {
            net.minecraft.world.item.ItemStack stack = drop.getItem();
            if (stack.is(PROGRESSION_ITEMS)) {
                return false;
            }
            if (stack.is(TROPHIES)) {
                return true;
            }
            int kept = AssistedMode.lootCount(stack.getCount());
            if (kept <= 0) {
                return true;
            }
            stack.setCount(kept);
            return false;
        });
    }

    public static boolean isAssisted(LivingEntity boss) {
        return boss.getPersistentData().getBoolean(ASSISTED_KEY);
    }

    /**
     * Switches a boss to Assisted mode: allowed before the fight starts (the summon point) or within the
     * Accord Sigil window after the first hit. @return whether the boss is now assisted.
     */
    public static boolean tryAssist(ServerLevel level, LivingEntity boss) {
        var data = boss.getPersistentData();
        if (!isBoss(boss) || data.getBoolean(ASSISTED_KEY)) {
            return false;
        }
        if (data.contains(FIGHT_START_KEY) && !AssistedMode.sigilStillValid(data.getLong(FIGHT_START_KEY), level.getGameTime())) {
            return false;
        }
        data.putBoolean(ASSISTED_KEY, true);
        refresh(level, boss, true);
        return true;
    }

    public static boolean isBoss(LivingEntity entity) {
        return !(entity instanceof ServerPlayer) && entity.getType().is(Tags.EntityTypes.BOSSES);
    }

    /** Recomputes the modifier from the players near the boss; {@code force} ignores the refresh interval. */
    public static void refresh(ServerLevel level, LivingEntity boss, boolean force) {
        long now = level.getGameTime();
        var data = boss.getPersistentData();
        if (!force && now - data.getLong(LAST_REFRESH_KEY) < REFRESH_TICKS && data.contains(LAST_REFRESH_KEY)) {
            return;
        }
        data.putLong(LAST_REFRESH_KEY, now);
        AttributeInstance maxHealth = boss.getAttribute(Attributes.MAX_HEALTH);
        if (maxHealth == null) {
            return;
        }
        double radiusSq = RADIUS_BLOCKS * RADIUS_BLOCKS;
        int players = (int) level.getServer().getPlayerList().getPlayers().stream()
                .filter(p -> p.level() == level && !p.isSpectator() && p.isAlive() && p.distanceToSqr(boss) <= radiusSq)
                .count();
        double extra = SCALING.healthMultiplier(players) * (isAssisted(boss) ? AssistedMode.HEALTH_MULTIPLIER : 1.0D) - 1.0D;
        AttributeModifier current = maxHealth.getModifier(MODIFIER_ID);
        if ((current == null ? 0.0D : current.amount()) == extra) {
            return;
        }
        float ratio = boss.getMaxHealth() > 0.0F ? boss.getHealth() / boss.getMaxHealth() : 1.0F;
        maxHealth.removeModifier(MODIFIER_ID);
        if (extra != 0.0D) {
            maxHealth.addPermanentModifier(new AttributeModifier(MODIFIER_ID, extra, AttributeModifier.Operation.ADD_MULTIPLIED_TOTAL));
        }
        boss.setHealth(ratio * boss.getMaxHealth());
    }
}
