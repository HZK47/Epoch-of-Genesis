package org.epochsofgenesis.events;

import java.util.ArrayList;
import java.util.List;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.item.ItemStack;
import top.theillusivec4.curios.api.CuriosApi;

/**
 * Reads the 4-slot {@code cdg:gadget_belt} Curios slot. Kept apart from {@link GadgetSync} so the
 * tier logic can be tested without loading Curios (its sync packets cannot be sent to the GameTest
 * server's mock connections).
 */
final class CuriosBelt {
    static final String SLOT_ID = "gadget_belt";

    private CuriosBelt() {}

    static final String LIFELINE_SLOT_ID = "lifeline";

    /** Consumes one single-use Lifeline Charm from the lifeline slot. */
    static void consumeCharm(ServerPlayer player) {
        CuriosApi.getCuriosInventory(player)
                .flatMap(handler -> handler.getStacksHandler(LIFELINE_SLOT_ID))
                .ifPresent(slot -> {
                    for (int i = 0; i < slot.getStacks().getSlots(); i++) {
                        ItemStack stack = slot.getStacks().getStackInSlot(i);
                        if (!stack.isEmpty() && org.epochsofgenesis.item.GadgetItems.lifelineTier(stack.getItem()) == 1) {
                            slot.getStacks().setStackInSlot(i, ItemStack.EMPTY);
                            return;
                        }
                    }
                });
    }

    static List<ItemStack> lifeline(ServerPlayer player) {
        return slotContents(player, LIFELINE_SLOT_ID);
    }

    static List<ItemStack> worn(ServerPlayer player) {
        return slotContents(player, SLOT_ID);
    }

    private static List<ItemStack> slotContents(ServerPlayer player, String slotId) {
        List<ItemStack> worn = new ArrayList<>();
        CuriosApi.getCuriosInventory(player)
                .flatMap(handler -> handler.getStacksHandler(slotId))
                .ifPresent(belt -> {
                    for (int slot = 0; slot < belt.getStacks().getSlots(); slot++) {
                        worn.add(belt.getStacks().getStackInSlot(slot));
                    }
                });
        return worn;
    }
}
