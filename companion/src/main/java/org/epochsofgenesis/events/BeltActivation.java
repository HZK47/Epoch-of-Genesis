package org.epochsofgenesis.events;

import java.util.List;
import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.item.ItemStack;
import org.epochsofgenesis.item.BeltGadget;

/** Server side of the belt hotkeys (GAD-006): fires the {@link BeltGadget} in a worn belt slot. */
public final class BeltActivation {
    private BeltActivation() {}

    /** Returns true if a gadget fired. The slot index comes from the client, so it is bounds-checked. */
    public static boolean activate(ServerPlayer player, int slot) {
        List<ItemStack> worn = CuriosBelt.worn(player);
        if (slot < 0 || slot >= worn.size()) {
            return false;
        }
        return activate(player, worn.get(slot));
    }

    public static boolean activate(ServerPlayer player, ItemStack stack) {
        if (stack.getItem() instanceof BeltGadget gadget) {
            return gadget.activate(player);
        }
        player.displayClientMessage(Component.translatable("cdg.belt.not_a_gadget"), true);
        return false;
    }
}
