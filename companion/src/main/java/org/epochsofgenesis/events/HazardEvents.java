package org.epochsofgenesis.events;

import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.effect.MobEffectInstance;
import net.minecraft.world.effect.MobEffects;
import net.neoforged.bus.api.SubscribeEvent;
import net.neoforged.fml.common.EventBusSubscriber;
import net.neoforged.neoforge.event.tick.PlayerTickEvent;
import org.epochsofgenesis.bootstrap.CdgCore;
import org.epochsofgenesis.combat.HazardKind;
import org.epochsofgenesis.item.HazardSuits;
import org.epochsofgenesis.combat.HazardMeter;
import org.epochsofgenesis.combat.UtilityGadget;
import org.epochsofgenesis.item.ResonanceTuning;

/**
 * Hazard meters (AD-043 to AD-045): Heat in the Nether, Cold in Iceika, Sound in Otherside, Pressure in the Abyss, Darkness in the Undergarden.
 * Each is checked once a second per player. Corruption, Temporal drift and Void are not built.
 */
@EventBusSubscriber(modid = CdgCore.MOD_ID)
public final class HazardEvents {
    private HazardEvents() {}

    @SubscribeEvent
    public static void onTick(PlayerTickEvent.Post event) {
        if (!(event.getEntity() instanceof ServerPlayer player) || player.tickCount % 20 != 0
                || player.isCreative() || player.isSpectator()) {
            return;
        }
        String realm = ResonanceTuning.realmOf(player.level().dimension().location().toString()).orElse("");
        for (HazardKind kind : HazardKind.values()) {
            step(player, kind, kind.realm().equals(realm) || (kind == HazardKind.VOID && onEndEdge(player)));
        }
    }

    static boolean onEndEdge(ServerPlayer player) {
        return HazardKind.isEndEdge(player.level().dimension().equals(net.minecraft.world.level.Level.END), player.getX(), player.getZ());
    }

    /** The Cleanse Injector clears infection-type meters (Darkness). */
    public static void cleanse(ServerPlayer player) {
        player.getPersistentData().remove(HazardKind.DARKNESS.key());
        player.getPersistentData().remove(HazardKind.CORRUPTION.key());
    }

    /** Heat step kept for callers and tests that predate the other meters. */
    public static double heatStep(ServerPlayer player, boolean exposed) {
        return step(player, HazardKind.HEAT, exposed);
    }

    /** Advances one meter one second and applies its effect; returns the new meter value. */
    public static double step(ServerPlayer player, HazardKind kind, boolean exposed) {
        var data = player.getPersistentData();
        double before = data.getDouble(kind.key());
        if (before == 0.0D && !exposed) {
            return 0.0D;
        }
        boolean suit = exposed && HazardSuits.powered(player, kind);
        if (suit) {
            HazardSuits.drain(player);
        }
        double meter = HazardMeter.next(before, exposed, suit || countered(player, kind), riseReduction(player, kind));
        if (meter != before) {
            data.putDouble(kind.key(), meter);
        }
        if (HazardMeter.damage(meter) > 0.0D) {
            punish(player, kind);
        }
        if (meter >= 50.0D && exposed) {
            player.displayClientMessage(Component.translatable("cdg.hazard." + kind.name().toLowerCase(java.util.Locale.ROOT), (int) meter), true);
        }
        return meter;
    }

    /** Gear that cuts a hazard's rise (AD-059): the Horologe Circlet for Temporal drift. */
    static double riseReduction(ServerPlayer player, HazardKind kind) {
        if (kind == HazardKind.TEMPORAL
                && player.getItemBySlot(net.minecraft.world.entity.EquipmentSlot.HEAD).getItem() instanceof org.epochsofgenesis.item.HorologeCircletItem) {
            return org.epochsofgenesis.item.HorologeCircletItem.TEMPORAL_RISE_REDUCTION;
        }
        return 0.0D;
    }

    static boolean countered(ServerPlayer player, HazardKind kind) {
        return switch (kind) {
            case HEAT -> player.hasEffect(MobEffects.FIRE_RESISTANCE) || ToggleGadgets.isOn(player, UtilityGadget.THERMAL_REGULATOR);
            case COLD -> ToggleGadgets.isOn(player, UtilityGadget.THERMAL_REGULATOR);
            case SOUND -> player.isShiftKeyDown() || ToggleGadgets.isOn(player, UtilityGadget.ECHO_DAMPER);
            case PRESSURE -> ToggleGadgets.isOn(player, UtilityGadget.PRESSURE_SEAL);
            case DARKNESS -> player.hasEffect(MobEffects.NIGHT_VISION);
            case VOID -> player.getPersistentData().getBoolean(VoidTetherEvents.WORN_KEY);
            case TEMPORAL -> org.epochsofgenesis.item.StillglassVialItem.wardActive(
                    player.getPersistentData().getLong(org.epochsofgenesis.item.StillglassVialItem.WARD_UNTIL_KEY), player.level().getGameTime());
            case CORRUPTION -> false; // only a Cleanse Injector clears Darkness/Corruption for now, see cleanse(); Temporal is countered by a Stillglass Vial ward (Horologe gear and Return Kit are not built)
        };
    }

    private static void punish(ServerPlayer player, HazardKind kind) {
        switch (kind) {
            case HEAT -> player.hurt(player.damageSources().hotFloor(), (float) HazardMeter.DAMAGE_PER_SECOND);
            case COLD -> player.hurt(player.damageSources().freeze(), (float) HazardMeter.DAMAGE_PER_SECOND);
            case PRESSURE -> player.hurt(player.damageSources().drown(), (float) HazardMeter.DAMAGE_PER_SECOND);
            case DARKNESS -> player.addEffect(new MobEffectInstance(MobEffects.DARKNESS, 200, 0, false, true));
            case SOUND -> player.addEffect(new MobEffectInstance(MobEffects.GLOWING, 200, 0, false, false)); // detected: revealed to mobs
            case CORRUPTION -> player.addEffect(new MobEffectInstance(MobEffects.WITHER, 100, 0, false, true));
            case VOID -> player.hurt(player.damageSources().magic(), (float) HazardMeter.DAMAGE_PER_SECOND);
            case TEMPORAL -> player.addEffect(new MobEffectInstance(MobEffects.MOVEMENT_SLOWDOWN, 100, 1, false, true)); // time drag
        }
    }
}
