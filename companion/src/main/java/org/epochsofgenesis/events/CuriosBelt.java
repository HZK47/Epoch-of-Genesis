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

    static List<ItemStack> worn(ServerPlayer player) {
        List<ItemStack> worn = new ArrayList<>();
        CuriosApi.getCuriosInventory(player)
                .flatMap(handler -> handler.getStacksHandler(SLOT_ID))
                .ifPresent(belt -> {
                    for (int slot = 0; slot < belt.getStacks().getSlots(); slot++) {
                        worn.add(belt.getStacks().getStackInSlot(slot));
                    }
                });
        return worn;
    }
}
