package org.epochsofgenesis.events;

import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.effect.MobEffects;
import net.minecraft.world.level.Level;
import net.neoforged.bus.api.SubscribeEvent;
import net.neoforged.fml.common.EventBusSubscriber;
import net.neoforged.neoforge.event.tick.PlayerTickEvent;
import org.epochsofgenesis.bootstrap.CdgCore;
import org.epochsofgenesis.combat.HazardMeter;
import org.epochsofgenesis.combat.UtilityGadget;

/**
 * Heat hazard meter (AD-043): exposure in the Nether, countered by Fire Resistance or a running Thermal Regulator.
 * The other seven meters and their realm sources are not built.
 */
@EventBusSubscriber(modid = CdgCore.MOD_ID)
public final class HazardEvents {
    static final String HEAT_KEY = "cdg_hazard_heat";

    private HazardEvents() {}

    @SubscribeEvent
    public static void onTick(PlayerTickEvent.Post event) {
        if (event.getEntity() instanceof ServerPlayer player && player.tickCount % 20 == 0 && !player.isCreative() && !player.isSpectator()) {
            heatStep(player, player.level().dimension() == Level.NETHER);
        }
    }

    /** Advances the Heat meter one second and applies the damage; returns the new meter value. */
    public static double heatStep(ServerPlayer player, boolean exposed) {
        var data = player.getPersistentData();
        double before = data.getDouble(HEAT_KEY);
        boolean countered = player.hasEffect(MobEffects.FIRE_RESISTANCE) || ToggleGadgets.isOn(player, UtilityGadget.THERMAL_REGULATOR);
        double meter = HazardMeter.next(before, exposed, countered);
        if (meter != before) {
            data.putDouble(HEAT_KEY, meter);
        }
        double damage = HazardMeter.damage(meter);
        if (damage > 0.0D) {
            player.hurt(player.damageSources().hotFloor(), (float) damage);
        }
        if (meter >= 50.0D && exposed) {
            player.displayClientMessage(Component.translatable("cdg.hazard.heat", (int) meter), true);
        }
        return meter;
    }
}
