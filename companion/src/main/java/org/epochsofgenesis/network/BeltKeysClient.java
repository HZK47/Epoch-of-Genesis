package org.epochsofgenesis.network;

import com.mojang.blaze3d.platform.InputConstants;
import net.minecraft.client.KeyMapping;
import net.minecraft.client.Minecraft;
import net.neoforged.api.distmarker.Dist;
import net.neoforged.bus.api.SubscribeEvent;
import net.neoforged.fml.common.EventBusSubscriber;
import net.neoforged.neoforge.client.event.ClientTickEvent;
import net.neoforged.neoforge.client.event.RegisterKeyMappingsEvent;
import net.neoforged.neoforge.network.PacketDistributor;
import org.epochsofgenesis.bootstrap.CdgCore;
import org.lwjgl.glfw.GLFW;

/** Client-only: four belt hotkeys (default Z, X, C, V) that ask the server to fire the matching belt slot. */
@EventBusSubscriber(modid = CdgCore.MOD_ID, value = Dist.CLIENT)
public final class BeltKeysClient {
    private static final int[] DEFAULTS = {GLFW.GLFW_KEY_Z, GLFW.GLFW_KEY_X, GLFW.GLFW_KEY_C, GLFW.GLFW_KEY_V};
    private static final KeyMapping[] KEYS = new KeyMapping[DEFAULTS.length];

    private BeltKeysClient() {}

    @SubscribeEvent
    public static void register(RegisterKeyMappingsEvent event) {
        for (int i = 0; i < KEYS.length; i++) {
            KEYS[i] = new KeyMapping("key.cdg.belt_gadget_" + (i + 1), InputConstants.Type.KEYSYM, DEFAULTS[i], "key.categories.cdg");
            event.register(KEYS[i]);
        }
    }

    @SubscribeEvent
    public static void tick(ClientTickEvent.Post event) {
        if (Minecraft.getInstance().player == null) {
            return;
        }
        for (int i = 0; i < KEYS.length; i++) {
            while (KEYS[i] != null && KEYS[i].consumeClick()) {
                PacketDistributor.sendToServer(new BeltGadgetPayload(i));
            }
        }
    }
}
