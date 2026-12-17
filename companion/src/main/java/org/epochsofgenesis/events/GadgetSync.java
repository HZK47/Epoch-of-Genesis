package org.epochsofgenesis.events;

import java.util.List;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.item.ItemStack;
import org.epochsofgenesis.item.GadgetItems;

/**
 * Derives the worn-gadget tier keys that the damage event reads from what a player carries (GAD-003:
 * of two gadgets of one kind only the strongest counts). Only gadgets worn in the 4-slot
 * Curios gadget belt count. Runs once per second per player.
 */
public final class GadgetSync {
    static final String SYNCED_KEY = "cdg_gadget_synced";

    private GadgetSync() {}

    /** Per-second entry point: reads the Curios belt and applies its tiers. */
    public static void sync(ServerPlayer player) {
        apply(player, CuriosBelt.worn(player));
        applyLifeline(player, CuriosBelt.lifeline(player));
    }

    /** Sets the Lifeline tier key from the lifeline slot (LIF-002: only the strongest works). */
    public static void applyLifeline(ServerPlayer player, List<ItemStack> worn) {
        int tier = 0;
        for (ItemStack stack : worn) {
            if (!stack.isEmpty()) {
                tier = org.epochsofgenesis.combat.LifelineRules.strongest(tier, GadgetItems.lifelineTier(stack.getItem()));
            }
        }
        player.getPersistentData().putInt(CdgGameplayEvents.LIFELINE_KEY, tier);
    }

    /** Applies the tier keys for the given worn stacks (GAD-003: the strongest of each kind counts). */
    public static void apply(ServerPlayer player, List<ItemStack> worn) {
        int nullifier = 0;
        int dampener = 0;
        boolean ward = false;
        for (ItemStack stack : worn) {
            if (stack.isEmpty()) {
                continue;
            }
            nullifier = Math.max(nullifier, GadgetItems.nullifierTier(stack.getItem()));
            dampener = Math.max(dampener, GadgetItems.dampenerTier(stack.getItem()));
            ward |= GadgetItems.isWard(stack.getItem());
        }
        CompoundTag data = player.getPersistentData();
        data.putBoolean(VoidTetherEvents.WORN_KEY, worn.stream().anyMatch(s -> s.is(GadgetItems.VOID_TETHER.get())));
        if (nullifier == 0 && dampener == 0 && !ward && !data.getBoolean(SYNCED_KEY)) {
            return; // never carried a gadget: leave keys alone (tests and other writers set them directly)
        }
        data.putInt(CdgGameplayEvents.NULLIFIER_KEY, nullifier);
        data.putInt(CdgGameplayEvents.DAMPENER_KEY, dampener);
        data.putBoolean(CdgGameplayEvents.WARD_KEY, ward);
        data.putBoolean(SYNCED_KEY, nullifier > 0 || dampener > 0 || ward);
    }
}
