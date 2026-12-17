package org.epochsofgenesis.events;

import java.util.EnumMap;
import java.util.Map;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerPlayer;
import net.neoforged.bus.api.SubscribeEvent;
import net.neoforged.fml.common.EventBusSubscriber;
import net.neoforged.neoforge.event.tick.PlayerTickEvent;
import org.epochsofgenesis.bootstrap.CdgCore;
import org.epochsofgenesis.combat.ToggleBits;
import org.epochsofgenesis.combat.UtilityGadget;
import org.epochsofgenesis.item.ToggleGadgetItem;

/** State and per-second drain of the continuous utility gadgets (GAD-006). The mask lives in the player's persistent data. */
@EventBusSubscriber(modid = CdgCore.MOD_ID)
public final class ToggleGadgets {
    static final String MASK_KEY = "cdg_toggles";
    private static final Map<UtilityGadget, ToggleGadgetItem> ITEMS = new EnumMap<>(UtilityGadget.class);

    private ToggleGadgets() {}

    public static void register(UtilityGadget gadget, ToggleGadgetItem item) {
        ITEMS.put(gadget, item);
    }

    public static boolean isOn(ServerPlayer player, UtilityGadget gadget) {
        return ToggleBits.isOn(player.getPersistentData().getInt(MASK_KEY), gadget);
    }

    /** Switches a gadget; switching on pays the first second and fails if the cells or belt cannot. */
    public static boolean set(ServerPlayer player, UtilityGadget gadget, boolean on) {
        ToggleGadgetItem item = ITEMS.get(gadget);
        if (item == null) {
            return false;
        }
        CompoundTag data = player.getPersistentData();
        if (on) {
            if (!CdgGameplayEvents.fireUtility(player, gadget)) {
                return false;
            }
            data.putInt(MASK_KEY, ToggleBits.with(data.getInt(MASK_KEY), gadget, true));
            item.apply(player);
        } else {
            data.putInt(MASK_KEY, ToggleBits.with(data.getInt(MASK_KEY), gadget, false));
            item.remove(player);
        }
        return true;
    }

    @SubscribeEvent
    public static void onTick(PlayerTickEvent.Post event) {
        if (!(event.getEntity() instanceof ServerPlayer player) || player.tickCount % 20 != 0) {
            return;
        }
        int mask = player.getPersistentData().getInt(MASK_KEY);
        if (mask == 0) {
            return;
        }
        for (UtilityGadget gadget : ToggleBits.active(mask)) {
            ToggleGadgetItem item = ITEMS.get(gadget);
            if (item == null) {
                continue;
            }
            if (CdgGameplayEvents.fireUtility(player, gadget)) {
                item.apply(player); // idempotent: restores transient modifiers after a relog
                item.tickSecond(player);
            } else {
                set(player, gadget, false);
                player.displayClientMessage(Component.translatable("cdg.toggle.cut_out", Component.translatable(item.getDescriptionId())), true);
            }
        }
    }
}
