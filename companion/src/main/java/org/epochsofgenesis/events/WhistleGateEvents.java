package org.epochsofgenesis.events;

import net.minecraft.network.chat.Component;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.level.ServerPlayer;
import net.neoforged.bus.api.SubscribeEvent;
import net.neoforged.fml.common.EventBusSubscriber;
import net.neoforged.neoforge.event.entity.player.PlayerInteractEvent;
import org.epochsofgenesis.bootstrap.CdgCore;
import org.epochsofgenesis.progression.EraData;

/** AD-083: the Dragon Whistle (AD-061) cannot be used before Era V. */
@EventBusSubscriber(modid = CdgCore.MOD_ID)
public final class WhistleGateEvents {
    private WhistleGateEvents() {}

    @SubscribeEvent
    public static void onUse(PlayerInteractEvent.RightClickItem event) {
        if (!(event.getEntity() instanceof ServerPlayer player)) {
            return;
        }
        if (denies(player, BuiltInRegistries.ITEM.getKey(event.getItemStack().getItem()))) {
            event.setCanceled(true);
        }
    }

    /** True (and tells the player) when {@code id} is a Dragon Whistle used before Era V. */
    public static boolean denies(ServerPlayer player, ResourceLocation id) {
        if (!WhistleGate.isWhistle(id.getNamespace(), id.getPath())
                || !WhistleGate.blocked(EraData.get(player.server).era())) {
            return false;
        }
        player.displayClientMessage(Component.translatable("cdg.whistle.too_early", WhistleGate.ERA), true);
        return true;
    }
}
