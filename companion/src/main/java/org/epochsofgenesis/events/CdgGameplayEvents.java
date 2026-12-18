package org.epochsofgenesis.events;

import net.minecraft.resources.ResourceLocation;
import net.minecraft.tags.DamageTypeTags;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.entity.ai.attributes.AttributeInstance;
import net.minecraft.world.entity.ai.attributes.AttributeModifier;
import net.minecraft.world.entity.ai.attributes.Attributes;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.player.Player;
import net.neoforged.bus.api.ICancellableEvent;
import net.neoforged.bus.api.SubscribeEvent;
import net.neoforged.fml.common.EventBusSubscriber;
import net.neoforged.neoforge.common.Tags;
import net.neoforged.neoforge.common.damagesource.DamageContainer;
import net.neoforged.neoforge.event.entity.EntityTeleportEvent;
import net.neoforged.neoforge.event.entity.EntityTravelToDimensionEvent;
import net.neoforged.neoforge.event.entity.living.LivingHealEvent;
import net.neoforged.neoforge.event.entity.living.LivingIncomingDamageEvent;
import net.neoforged.neoforge.event.entity.player.PlayerEvent;
import net.neoforged.neoforge.event.server.ServerStartingEvent;
import net.neoforged.neoforge.event.tick.PlayerTickEvent;
import net.neoforged.neoforge.event.server.ServerStoppedEvent;
import org.epochsofgenesis.bootstrap.CdgCore;
import org.epochsofgenesis.combat.CombatCaps;
import org.epochsofgenesis.combat.ExposureRules;
import org.epochsofgenesis.combat.GadgetState;
import org.epochsofgenesis.combat.HealBudget;
import org.epochsofgenesis.combat.PvpPolicy;
import org.epochsofgenesis.combat.SpeedCaps;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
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
    private static volatile org.epochsofgenesis.combat.CombatLogBodies bodies;
    private static volatile HealBudget heals;
    private static volatile ExposureRules exposure;
    private static volatile SpeedCaps speed;

    private static final String TIER_KEY = "cdg_armour_ceiling";
    private static final String PVP_KEY = "cdg_pvp_opt_in";
    // Worn defence gadget tiers (DMG-001/GAD-005). The gadget items will set these; until they exist
    // nothing does, so no player is affected. Stored in persistent data, 0 or absent means not worn.
    static final String NULLIFIER_KEY = "cdg_gadget_nullifier";
    static final String DAMPENER_KEY = "cdg_gadget_dampener";
    static final String WARD_KEY = "cdg_gadget_ward";
    static final String GADGET_PENALTY_KEY = "cdg_gadget_penalty_until";
    static final double GADGET_PENALTY_FRACTION = 0.15D;
    static final long GADGET_PENALTY_TICKS = 3L * 20L;
    public static final String LIFELINE_KEY = "cdg_lifeline";
    static final String LIFELINE_READY_KEY = "cdg_lifeline_ready_at";
    static final String IMMUNE_UNTIL_KEY = "cdg_immune_until";
    /** Resistance level after a Phoenix Coil revive; the spec gives only the duration (2 s). Agent default: V, full immunity. */
    private static final int RESISTANCE_AMPLIFIER = 4;
    private static final Map<UUID, GadgetState> GADGETS = new HashMap<>();
    private static final Map<UUID, int[]> GADGET_TIERS = new HashMap<>();
    private static final ResourceLocation WALK_SPEED_CAP_ID =
            ResourceLocation.fromNamespaceAndPath(CdgCore.RESOURCE_NAMESPACE, "walk_speed_cap");
    private static final ResourceLocation MAX_HEALTH_CAP_ID =
            ResourceLocation.fromNamespaceAndPath(CdgCore.RESOURCE_NAMESPACE, "max_health_cap");
    private static final int MAX_HEALTH_CHECK_INTERVAL_TICKS = 20;

    private CdgGameplayEvents() {}

    /** True between server start and stop, once config-backed state is built. */
    public static boolean isActive() {
        return caps != null && lock != null && heals != null && exposure != null && speed != null;
    }

    /** True when the player is currently combat-locked (used by runtime tests and future UI). */
    public static boolean isInCombatLock(ServerPlayer player) {
        CombatLock l = lock;
        return l != null && l.isLocked(player.getUUID(), player.level().getGameTime());
    }

    /** Test hook: puts the player into the combat lock as if they had just been hit. */
    public static void lockForTests(ServerPlayer player) {
        CombatLock l = lock;
        if (l != null) {
            l.onPlayerOrBossDamage(player.getUUID(), player.level().getGameTime());
        }
    }

    /** Test hook: clears the player's combat lock. */
    public static void unlockForTests(ServerPlayer player) {
        CombatLock l = lock;
        if (l != null) {
            l.forget(player.getUUID());
        }
    }

    /** PVP-001: whether the player has PvP switched on (stored in persistent data, off by default). */
    public static boolean isPvpOptedIn(ServerPlayer player) {
        return player.getPersistentData().getBoolean(PVP_KEY);
    }

    public static void setPvpOptIn(ServerPlayer player, boolean optedIn) {
        player.getPersistentData().putBoolean(PVP_KEY, optedIn);
    }

    @SubscribeEvent
    public static void onServerStarting(ServerStartingEvent event) {
        CdgServerConfig cfg = CdgServerConfig.get();
        caps = new CombatCaps(cfg.combatCapsConfig());
        lock = new CombatLock(cfg.combatLockConfig());
        bodies = new org.epochsofgenesis.combat.CombatLogBodies(cfg.combatLockConfig().lockSeconds());
        heals = new HealBudget(caps);
        exposure = new ExposureRules(cfg.exposureConfig());
        speed = new SpeedCaps(cfg.speedConfig());
    }

    @SubscribeEvent
    public static void onServerStopped(ServerStoppedEvent event) {
        caps = null;
        GADGETS.clear();
        GADGET_TIERS.clear();
        lock = null;
        bodies = null;
        heals = null;
        exposure = null;
        speed = null;
    }

    @SubscribeEvent
    public static void onIncomingDamage(LivingIncomingDamageEvent event) {
        CombatCaps c = caps;
        CombatLock l = lock;
        if (c == null || l == null) {
            return;
        }
        // PVP-001: a player-versus-player hit only lands when the policy allows it. Team, claim and
        // arena facts are not integrated yet, so only the opt-in flags decide for now.
        if (event.getEntity() instanceof ServerPlayer target
                && event.getSource().getEntity() instanceof ServerPlayer attacker && attacker != target
                && !PvpPolicy.hitLands(PvpPolicy.Context.flagsOnly(isPvpOptedIn(attacker), isPvpOptedIn(target)))) {
            event.setCanceled(true);
            return;
        }
        // ENC-004 Resonant: each hit by the wielder charges their worn gadget cells.
        if (event.getSource().getEntity() instanceof ServerPlayer wielder) {
            int resonant = enchantLevel(wielder, wielder.getMainHandItem(), RESONANT);
            if (resonant > 0) {
                EnergyDraw.fill(wornCells(wielder), org.epochsofgenesis.combat.UniqueEnchantRules.resonantFe(resonant));
            }
        }
        // GAD-008: for 3 s after a defence gadget fires, its wearer deals 15% less damage.
        if (event.getSource().getEntity() instanceof ServerPlayer striker
                && striker.level().getGameTime() < striker.getPersistentData().getLong(GADGET_PENALTY_KEY)) {
            event.setAmount((float) (event.getAmount() * (1.0D - GADGET_PENALTY_FRACTION)));
        }
        ExposureRules x = exposure;
        if (x != null) {
            event.setAmount((float) x.adjust(event.getAmount(), event.getEntity().isFallFlying(),
                    event.getSource().is(DamageTypeTags.IS_PROJECTILE)));
        }
        event.setAmount((float) c.clampDamage(event.getAmount()));
        if (event.getEntity() instanceof ServerPlayer wearer) {
            applyGadgetLayers(event, wearer);
            if (event.getSource().getDirectEntity() instanceof net.minecraft.world.entity.player.Player attacker) {
                GadgetCounters.axeHit(attacker, wearer);
            }
        }
        // CAP-001: one ruleset for every living entity; only the stored player tier can differ.
        CombatCaps.CeilingTier tier = event.getEntity() instanceof ServerPlayer defender
                ? tierOf(defender) : CombatCaps.CeilingTier.BASE;
        addReductionCaps(event, c, tier);
        if (event.getEntity() instanceof ServerPlayer victim && isPlayerOrBoss(event.getSource().getEntity())) {
            l.onPlayerOrBossDamage(victim.getUUID(), victim.level().getGameTime());
        }
    }

    /**
     * DMG-001: the gadget layers (Kinetic Ward, Aegis Nullifier, Kinetic Dampener) run before
     * Protection enchantments and armour, which the reduction modifiers below handle. FE draw is not
     * modelled yet, and the mace fall bonus is not detected, so the Ward never triggers.
     */
    /**
     * Fires a utility gadget for the player (GAD-006): draws its FE from the worn cells and adds its Heat to the
     * belt meter, refusing if the cells cannot pay or the belt is shut down. The belt state is created on first
     * use from the worn defence gadgets and replaced when a hit sees different worn tiers.
     */
    public static boolean fireUtility(ServerPlayer player, org.epochsofgenesis.combat.UtilityGadget gadget) {
        net.minecraft.nbt.CompoundTag data = player.getPersistentData();
        GadgetState state = GADGETS.computeIfAbsent(player.getUUID(), id -> new GadgetState(
                data.getInt(NULLIFIER_KEY), data.getInt(DAMPENER_KEY), data.getBoolean(WARD_KEY)));
        List<ItemStack> cells = wornCells(player);
        if (!state.useUtility(player.level().getGameTime(), gadget, EnergyDraw.available(cells))) {
            return false;
        }
        EnergyDraw.draw(cells, gadget.fe());
        return true;
    }

    private static void applyGadgetLayers(LivingIncomingDamageEvent event, ServerPlayer wearer) {
        net.minecraft.nbt.CompoundTag data = wearer.getPersistentData();
        if (wearer.level().getGameTime() < data.getLong(IMMUNE_UNTIL_KEY)) {
            event.setCanceled(true); // Continuity Anchor immunity window
            return;
        }
        int nullifier = data.getInt(NULLIFIER_KEY);
        int dampener = data.getInt(DAMPENER_KEY);
        boolean ward = data.getBoolean(WARD_KEY);
        UUID id = wearer.getUUID();
        if (nullifier <= 0 && dampener <= 0 && !ward) {
            GADGETS.remove(id);
            GADGET_TIERS.remove(id);
            return;
        }
        int[] tiers = {nullifier, dampener, ward ? 1 : 0};
        GadgetState state = GADGETS.get(id);
        if (state == null || !java.util.Arrays.equals(GADGET_TIERS.get(id), tiers)) {
            state = new GadgetState(nullifier, dampener, ward);
            GADGETS.put(id, state);
            GADGET_TIERS.put(id, tiers);
        }
        double fallBonus = maceFallBonus(event, wearer);
        List<ItemStack> cells = wornCells(wearer);
        var result = state.onHit(wearer.level().getGameTime(), event.getAmount(), fallBonus, EnergyDraw.available(cells));
        EnergyDraw.draw(cells, result.feCost());
        if (result.feCost() > 0L) { // a gadget actually fired
            data.putLong(GADGET_PENALTY_KEY, wearer.level().getGameTime() + GADGET_PENALTY_TICKS);
        }
        event.setAmount((float) result.remaining());
    }

    /**
     * LIF-002: a worn Lifeline Charm prevents one death and leaves 2 hearts. Phoenix Coil and
     * Continuity Anchor are modelled in {@code LifelineRules} but not enforced: they need FE draw and
     * per-player cooldowns first.
     */
    @SubscribeEvent(priority = net.neoforged.bus.api.EventPriority.HIGHEST)
    public static void onLethal(net.neoforged.neoforge.event.entity.living.LivingDeathEvent event) {
        if (!(event.getEntity() instanceof ServerPlayer player)) {
            return;
        }
        net.minecraft.nbt.CompoundTag data = player.getPersistentData();
        int tier = data.getInt(LIFELINE_KEY);
        var revive = org.epochsofgenesis.combat.LifelineRules.forTier(tier, player.getMaxHealth());
        if (revive == null) {
            return;
        }
        long now = player.level().getGameTime();
        List<ItemStack> cells = wornCells(player);
        if (revive.feCost() > 0L) { // Phoenix Coil and Continuity Anchor: cooldown and FE gate (AD-007 applies)
            if (now < data.getLong(LIFELINE_READY_KEY) || EnergyDraw.available(cells) < revive.feCost()) {
                return;
            }
            EnergyDraw.draw(cells, revive.feCost());
            int bond = enchantLevel(player, player.getItemBySlot(net.minecraft.world.entity.EquipmentSlot.CHEST), PHOENIX_BOND);
            data.putLong(LIFELINE_READY_KEY, now
                    + org.epochsofgenesis.combat.UniqueEnchantRules.phoenixBondCooldown(revive.cooldownTicks(), bond));
        }
        event.setCanceled(true);
        if (revive.clearsEffects()) {
            player.removeAllEffects();
        }
        player.setHealth((float) revive.healthPoints());
        if (revive.resistanceTicks() > 0) {
            player.addEffect(new net.minecraft.world.effect.MobEffectInstance(
                    net.minecraft.world.effect.MobEffects.DAMAGE_RESISTANCE, revive.resistanceTicks(), RESISTANCE_AMPLIFIER));
        }
        if (revive.immunityTicks() > 0) {
            data.putLong(IMMUNE_UNTIL_KEY, now + revive.immunityTicks());
        }
        if (revive.consumedOnUse()) {
            data.putInt(LIFELINE_KEY, 0);
            if (net.neoforged.fml.ModList.get().isLoaded("curios")) {
                CuriosBelt.consumeCharm(player);
            }
        }
    }

    private static final Map<UUID, List<ItemStack>> CELL_OVERRIDES = new HashMap<>();

    /** GameTest hook: stands in for the Curios belt cells of one player; pass null to remove. */
    public static void setCellsForTests(UUID player, List<ItemStack> cells) {
        if (cells == null) {
            CELL_OVERRIDES.remove(player);
        } else {
            CELL_OVERRIDES.put(player, cells);
        }
    }

    /** FE sources worn in the gadget belt (GAD-004); none without Curios. */
    static List<ItemStack> wornCells(ServerPlayer player) {
        List<ItemStack> override = CELL_OVERRIDES.get(player.getUUID());
        if (override != null) {
            return override;
        }
        return net.neoforged.fml.ModList.get().isLoaded("curios") ? CuriosBelt.worn(player) : List.of();
    }

    /**
     * CAP-008: walking at most 3x and flying at most 4x vanilla speed. Runs from the per-second player
     * tick; the walking cap works like the max-health cap (own modifier removed, uncapped value read,
     * a negative modifier cancels the excess). Gliding speed is not an attribute and is not covered.
     */
    public static void capSpeed(ServerPlayer player) {
        SpeedCaps s = speed;
        if (s == null) {
            return;
        }
        AttributeInstance walk = player.getAttribute(Attributes.MOVEMENT_SPEED);
        if (walk != null) {
            walk.removeModifier(WALK_SPEED_CAP_ID);
            double excess = s.walkExcess(walk.getValue());
            if (excess > 0.0D) {
                walk.addTransientModifier(new AttributeModifier(WALK_SPEED_CAP_ID, -excess,
                        AttributeModifier.Operation.ADD_VALUE));
            }
        }
        var abilities = player.getAbilities();
        float flyCap = (float) s.clampFlySpeed(abilities.getFlyingSpeed());
        if (flyCap < abilities.getFlyingSpeed()) {
            abilities.setFlyingSpeed(flyCap);
            player.onUpdateAbilities();
        }
    }

    private static final net.minecraft.resources.ResourceKey<net.minecraft.world.item.enchantment.Enchantment> RESONANT =
            net.minecraft.resources.ResourceKey.create(net.minecraft.core.registries.Registries.ENCHANTMENT,
                    ResourceLocation.fromNamespaceAndPath(CdgCore.RESOURCE_NAMESPACE, "resonant"));
    private static final net.minecraft.resources.ResourceKey<net.minecraft.world.item.enchantment.Enchantment> PHOENIX_BOND =
            net.minecraft.resources.ResourceKey.create(net.minecraft.core.registries.Registries.ENCHANTMENT,
                    ResourceLocation.fromNamespaceAndPath(CdgCore.RESOURCE_NAMESPACE, "phoenix_bond"));

    /** Level of a pack enchantment on a stack, 0 when absent or the enchantment is not loaded. */
    private static int enchantLevel(ServerPlayer player, ItemStack stack,
            net.minecraft.resources.ResourceKey<net.minecraft.world.item.enchantment.Enchantment> key) {
        if (stack.isEmpty()) {
            return 0;
        }
        return player.level().registryAccess().registryOrThrow(net.minecraft.core.registries.Registries.ENCHANTMENT)
                .getHolder(key).map(holder -> net.minecraft.world.item.enchantment.EnchantmentHelper
                        .getItemEnchantmentLevel(holder, stack)).orElse(0);
    }

    private static final net.minecraft.resources.ResourceKey<net.minecraft.world.item.enchantment.Enchantment> ANCHORED =
            net.minecraft.resources.ResourceKey.create(net.minecraft.core.registries.Registries.ENCHANTMENT,
                    ResourceLocation.fromNamespaceAndPath(CdgCore.RESOURCE_NAMESPACE, "anchored"));
    private static final ResourceLocation ANCHORED_MODIFIER_ID =
            ResourceLocation.fromNamespaceAndPath(CdgCore.RESOURCE_NAMESPACE, "anchored_knockback_resistance");
    private static final double ANCHORED_STILL_BLOCKS = 0.2D;
    private static final Map<UUID, Object[]> ANCHOR_STATE = new HashMap<>();

    /**
     * ENC-004 Anchored: called once a second per player. Standing still (moved under 0.2 blocks since
     * the last second) grows knockback resistance; moving resets it.
     */
    public static void anchoredTick(ServerPlayer player) {
        int level = enchantLevel(player, player.getItemBySlot(net.minecraft.world.entity.EquipmentSlot.LEGS), ANCHORED);
        AttributeInstance resistance = player.getAttribute(Attributes.KNOCKBACK_RESISTANCE);
        if (resistance == null) {
            return;
        }
        resistance.removeModifier(ANCHORED_MODIFIER_ID);
        if (level <= 0) {
            ANCHOR_STATE.remove(player.getUUID());
            return;
        }
        net.minecraft.world.phys.Vec3 now = player.position();
        Object[] state = ANCHOR_STATE.get(player.getUUID());
        int still = 0;
        if (state != null && ((net.minecraft.world.phys.Vec3) state[0]).distanceTo(now) <= ANCHORED_STILL_BLOCKS) {
            still = (Integer) state[1] + 1;
        }
        ANCHOR_STATE.put(player.getUUID(), new Object[] {now, still});
        double bonus = org.epochsofgenesis.combat.UniqueEnchantRules.anchoredResistance(level, still);
        if (bonus > 0.0D) {
            resistance.addTransientModifier(new AttributeModifier(ANCHORED_MODIFIER_ID, bonus,
                    AttributeModifier.Operation.ADD_VALUE));
        }
    }

    /** DMG-003: the fall-distance part of a mace hit, as vanilla computes it, never more than the hit. */
    private static double maceFallBonus(LivingIncomingDamageEvent event, ServerPlayer wearer) {
        if (event.getSource().getDirectEntity() instanceof net.minecraft.world.entity.player.Player attacker
                && attacker.getMainHandItem().getItem() instanceof net.minecraft.world.item.MaceItem mace) {
            double bonus = mace.getAttackDamageBonus(wearer, event.getAmount(), event.getSource());
            return Math.max(0.0D, Math.min(bonus, event.getAmount()));
        }
        return 0.0D;
    }

    /**
     * CAP-003/CAP-004. NeoForge applies reductions in the order armour, mob effects, enchantments and
     * hands each function the reduction in damage points; the damage entering a stage is
     * {@code container.getNewDamage()} at call time. Runtime behavior is unverified.
     */
    private static void addReductionCaps(LivingIncomingDamageEvent event, CombatCaps c, CombatCaps.CeilingTier tier) {
        final double original = event.getAmount();
        event.addReductionModifier(DamageContainer.Reduction.ARMOR,
                (container, reduction) -> (float) c.capArmourReduction(reduction, container.getNewDamage(), original, tier));
        event.addReductionModifier(DamageContainer.Reduction.ENCHANTMENTS,
                (container, reduction) -> (float) c.capEnchantmentReduction(reduction, container.getNewDamage(), original, tier));
    }

    /** Armour Ceiling tier stored per player in persistent data; raising it is not implemented yet. */
    static CombatCaps.CeilingTier tierOf(ServerPlayer player) {
        int stored = player.getPersistentData().getInt(TIER_KEY);
        CombatCaps.CeilingTier[] tiers = CombatCaps.CeilingTier.values();
        return tiers[Math.max(0, Math.min(stored, tiers.length - 1))];
    }

    @SubscribeEvent
    public static void onClone(PlayerEvent.Clone event) {
        int stored = event.getOriginal().getPersistentData().getInt(TIER_KEY);
        if (stored > 0) {
            event.getEntity().getPersistentData().putInt(TIER_KEY, stored);
        }
        if (event.getOriginal().getPersistentData().getBoolean(PVP_KEY)) {
            event.getEntity().getPersistentData().putBoolean(PVP_KEY, true);
        }
        // Lifeline cooldown and immunity are absolute game times: dying must not reset them (LIF-002).
        for (String key : new String[] {LIFELINE_READY_KEY, IMMUNE_UNTIL_KEY, org.epochsofgenesis.travel.WaystoneTravelRequirement.READY_KEY}) {
            long stamp = event.getOriginal().getPersistentData().getLong(key);
            if (stamp > 0L) {
                event.getEntity().getPersistentData().putLong(key, stamp);
            }
        }
        if (event.getOriginal().getPersistentData().contains("cdg_proficiency")) {
            event.getEntity().getPersistentData().put("cdg_proficiency",
                    event.getOriginal().getPersistentData().getCompound("cdg_proficiency").copy());
        }
    }

    /**
     * CAP-006. Checked once per second per player (bounded work): the cap's own modifier is removed,
     * the uncapped value is read, and a negative modifier cancels any excess over the limit.
     */
    @SubscribeEvent
    public static void onPlayerTick(PlayerTickEvent.Post event) {
        if (event.getEntity() instanceof ServerPlayer carrier && carrier.tickCount % MAX_HEALTH_CHECK_INTERVAL_TICKS == 0
                && net.neoforged.fml.ModList.get().isLoaded("curios")) {
            GadgetSync.sync(carrier);
        }
        CombatCaps c = caps;
        if (c == null || !(event.getEntity() instanceof ServerPlayer player)
                || player.tickCount % MAX_HEALTH_CHECK_INTERVAL_TICKS != 0) {
            return;
        }
        AttributeInstance health = player.getAttribute(Attributes.MAX_HEALTH);
        if (health == null) {
            return;
        }
        stripUnbreakable(player);
        capSpeed(player);
        anchoredTick(player);
        health.removeModifier(MAX_HEALTH_CAP_ID);
        double excess = c.maxHealthExcess(health.getValue());
        if (excess > 0.0D) {
            health.addTransientModifier(new AttributeModifier(MAX_HEALTH_CAP_ID, -excess,
                    AttributeModifier.Operation.ADD_VALUE));
        }
    }

    /** CAP-009 first slice (AD-067): unbreakable tools and armour carried by survival players become breakable. */
    public static void stripUnbreakable(ServerPlayer player) {
        boolean creative = player.getAbilities().instabuild;
        for (var stack : player.getInventory().items) {
            stripOne(stack, creative);
        }
        for (var stack : player.getInventory().armor) {
            stripOne(stack, creative);
        }
        for (var stack : player.getInventory().offhand) {
            stripOne(stack, creative);
        }
    }

    private static void stripOne(net.minecraft.world.item.ItemStack stack, boolean creative) {
        if (!stack.isEmpty() && org.epochsofgenesis.combat.DurabilityCaps.shouldStripUnbreakable(
                stack.getItem().components().has(net.minecraft.core.component.DataComponents.MAX_DAMAGE),
                stack.has(net.minecraft.core.component.DataComponents.UNBREAKABLE), creative)) {
            stack.remove(net.minecraft.core.component.DataComponents.UNBREAKABLE);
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

    /**
     * PVP-005: in combat, wind charges share the 3 s mobility cooldown with dashes and blinks. Outside
     * combat they are unrestricted. A refused charge is not spawned.
     */
    @SubscribeEvent
    public static void onWindChargeLaunch(net.neoforged.neoforge.event.entity.EntityJoinLevelEvent event) {
        CombatLock l = lock;
        if (l == null || event.getLevel().isClientSide()
                || !(event.getEntity() instanceof net.minecraft.world.entity.projectile.windcharge.AbstractWindCharge charge)
                || !(charge.getOwner() instanceof ServerPlayer player)) {
            return;
        }
        long now = player.level().getGameTime();
        if (!l.isLocked(player.getUUID(), now)) {
            return;
        }
        if (l.evaluate(player.getUUID(), 0.0D, false, now) == CombatLock.Verdict.ALLOWED) {
            l.commitMobility(player.getUUID(), 0.0D, false, now);
        } else {
            event.setCanceled(true);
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
    public static void onLogin(PlayerEvent.PlayerLoggedInEvent event) {
        if (!(event.getEntity() instanceof ServerPlayer sp) || bodies == null) {
            return;
        }
        long now = sp.level().getGameTime();
        bodies.onLogin(sp.getUUID(), now);
        for (net.minecraft.server.level.ServerLevel level : sp.server.getAllLevels()) {
            for (var body : level.getEntities(org.epochsofgenesis.entity.CombatLogEntities.COMBAT_LOG_BODY.get(),
                    b -> sp.getUUID().equals(b.owner()))) {
                body.discard();
            }
        }
        if (org.epochsofgenesis.entity.CombatLogPunished.get(sp.server).consume(sp.getUUID())) {
            sp.getInventory().clearContent();
            sp.sendSystemMessage(net.minecraft.network.chat.Component.translatable("cdg.combat_log.killed"));
        }
    }

    @SubscribeEvent
    public static void onLogout(PlayerEvent.PlayerLoggedOutEvent event) {
        CombatLock l = lock;
        if (l != null && bodies != null && event.getEntity() instanceof ServerPlayer sp) {
            long now = sp.level().getGameTime();
            if (bodies.onLogout(sp.getUUID(), l.isLocked(sp.getUUID(), now), now)) {
                org.epochsofgenesis.entity.CombatLogBody body =
                        org.epochsofgenesis.entity.CombatLogEntities.COMBAT_LOG_BODY.get().create(sp.serverLevel());
                if (body != null) {
                    body.moveTo(sp.getX(), sp.getY(), sp.getZ(), sp.getYRot(), sp.getXRot());
                    body.adopt(sp, now + (long) CdgServerConfig.get().combatLockConfig().lockSeconds() * 20L);
                    sp.serverLevel().addFreshEntity(body);
                }
            }
        }
        if (l != null) {
            l.forget(event.getEntity().getUUID());
            GADGETS.remove(event.getEntity().getUUID());
            ANCHOR_STATE.remove(event.getEntity().getUUID());
            GADGET_TIERS.remove(event.getEntity().getUUID());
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
