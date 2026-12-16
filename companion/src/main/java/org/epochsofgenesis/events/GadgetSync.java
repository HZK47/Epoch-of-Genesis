package org.epochsofgenesis.events;

import net.minecraft.nbt.CompoundTag;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.entity.player.Inventory;
import net.minecraft.world.item.ItemStack;
import org.epochsofgenesis.item.GadgetItems;

/**
 * Derives the worn-gadget tier keys that the damage event reads from what a player carries (GAD-003:
 * of two gadgets of one kind only the strongest counts). Interim rule until the Curios belt exists:
 * the whole inventory counts. Runs once per second per player, a 41-slot scan.
 */
public final class GadgetSync {
    static final String SYNCED_KEY = "cdg_gadget_synced";

    private GadgetSync() {}

    public static void sync(ServerPlayer player) {
        int nullifier = 0;
        int dampener = 0;
        boolean ward = false;
        Inventory inventory = player.getInventory();
        for (int slot = 0; slot < inventory.getContainerSize(); slot++) {
            ItemStack stack = inventory.getItem(slot);
            if (stack.isEmpty()) {
                continue;
            }
            nullifier = Math.max(nullifier, GadgetItems.nullifierTier(stack.getItem()));
            dampener = Math.max(dampener, GadgetItems.dampenerTier(stack.getItem()));
            ward |= GadgetItems.isWard(stack.getItem());
        }
        CompoundTag data = player.getPersistentData();
        if (nullifier == 0 && dampener == 0 && !ward && !data.getBoolean(SYNCED_KEY)) {
            return; // never carried a gadget: leave keys alone (tests and other writers set them directly)
        }
        data.putInt(CdgGameplayEvents.NULLIFIER_KEY, nullifier);
        data.putInt(CdgGameplayEvents.DAMPENER_KEY, dampener);
        data.putBoolean(CdgGameplayEvents.WARD_KEY, ward);
        data.putBoolean(SYNCED_KEY, nullifier > 0 || dampener > 0 || ward);
    }
}
