package org.epochsofgenesis.events;

import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerPlayer;
import net.neoforged.bus.api.SubscribeEvent;
import net.neoforged.fml.common.EventBusSubscriber;
import net.neoforged.neoforge.event.entity.player.PlayerEvent;
import org.epochsofgenesis.bootstrap.CdgCore;
import org.epochsofgenesis.travel.RealmDiscoveryData;

/** Unlocks a realm's waystones when the player arrives there on foot (TRV-008). */
@EventBusSubscriber(modid = CdgCore.MOD_ID)
public final class RealmDiscoveryEvents {
    private RealmDiscoveryEvents() {}

    @SubscribeEvent
    public static void onChangedDimension(PlayerEvent.PlayerChangedDimensionEvent event) {
        if (event.getEntity() instanceof ServerPlayer player
                && RealmDiscoveryData.onArrival(player, event.getTo().location(), player.level().getGameTime())) {
            player.displayClientMessage(Component.translatable("cdg.realm.discovered", event.getTo().location().toString()), true);
        }
    }
}
