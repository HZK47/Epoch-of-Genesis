package org.epochsofgenesis.network;

import net.minecraft.server.level.ServerPlayer;
import net.neoforged.bus.api.SubscribeEvent;
import net.neoforged.fml.common.EventBusSubscriber;
import net.neoforged.neoforge.network.event.RegisterPayloadHandlersEvent;
import org.epochsofgenesis.bootstrap.CdgCore;
import org.epochsofgenesis.events.BeltActivation;

/** Registers the mod's network payloads (version 1). */
@EventBusSubscriber(modid = CdgCore.MOD_ID)
public final class CdgNetwork {
    private CdgNetwork() {}

    @SubscribeEvent
    public static void register(RegisterPayloadHandlersEvent event) {
        event.registrar("1").playToServer(BeltGadgetPayload.TYPE, BeltGadgetPayload.CODEC, (payload, context) -> {
            if (context.player() instanceof ServerPlayer player) {
                BeltActivation.activate(player, payload.slot());
            }
        });
    }
}
