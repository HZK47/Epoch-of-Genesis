package org.epochsofgenesis.events;

import net.minecraft.server.level.ServerPlayer;
import net.neoforged.bus.api.EventPriority;
import net.neoforged.bus.api.SubscribeEvent;
import net.neoforged.fml.common.EventBusSubscriber;
import net.neoforged.neoforge.event.VanillaGameEvent;
import net.neoforged.neoforge.event.entity.living.LivingIncomingDamageEvent;
import org.epochsofgenesis.bootstrap.CdgCore;
import org.epochsofgenesis.combat.EchoDamperRules;
import org.epochsofgenesis.combat.UtilityGadget;

/** Echo Damper (GAD-006): cancels the wearer's game events (the source of sculk vibrations) while it is on. */
@EventBusSubscriber(modid = CdgCore.MOD_ID)
public final class EchoDamperEvents {
    static final String BROKEN_KEY = "cdg_echo_broken";

    private EchoDamperEvents() {}

    @SubscribeEvent(priority = EventPriority.HIGH)
    public static void onGameEvent(VanillaGameEvent event) {
        if (event.getCause() instanceof ServerPlayer player && suppressed(player)) {
            event.setCanceled(true);
        }
    }

    /** Attacking breaks the damper for 3 s. */
    @SubscribeEvent(priority = EventPriority.LOWEST)
    public static void onAttack(LivingIncomingDamageEvent event) {
        if (event.getSource().getEntity() instanceof ServerPlayer player) {
            player.getPersistentData().putLong(BROKEN_KEY, EchoDamperRules.brokenUntil(player.level().getGameTime()));
        }
    }

    public static boolean suppressed(ServerPlayer player) {
        var data = player.getPersistentData();
        return EchoDamperRules.suppresses(ToggleGadgets.isOn(player, UtilityGadget.ECHO_DAMPER),
                player.level().getGameTime(), data.getLong(BROKEN_KEY));
    }
}
