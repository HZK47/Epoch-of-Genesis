package org.epochsofgenesis.item;

import net.minecraft.core.component.DataComponents;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.component.CustomData;

/** The ritual mark and binding count that the Binding Ritual (ANV-002) keeps in an item's custom data. */
public final class BindingMarks {
    public static final String MARKED_KEY = "cdg_ritual_marked";
    public static final String BINDINGS_KEY = "cdg_bindings";
    /** Unspent bindings a Binding Charter has granted this item. */
    public static final String CREDITS_KEY = "cdg_binding_credits";

    private BindingMarks() {}

    public static boolean isMarked(ItemStack stack) {
        return read(stack).getBoolean(MARKED_KEY) || credits(stack) > 0;
    }

    public static int credits(ItemStack stack) {
        return read(stack).getInt(CREDITS_KEY);
    }

    public static void setCredits(ItemStack stack, int count) {
        CustomData.update(DataComponents.CUSTOM_DATA, stack, tag -> tag.putInt(CREDITS_KEY, count));
    }

    public static int bindings(ItemStack stack) {
        return read(stack).getInt(BINDINGS_KEY);
    }

    public static void mark(ItemStack stack) {
        CustomData.update(DataComponents.CUSTOM_DATA, stack, tag -> tag.putBoolean(MARKED_KEY, true));
    }

    public static void setBindings(ItemStack stack, int count) {
        CustomData.update(DataComponents.CUSTOM_DATA, stack, tag -> tag.putInt(BINDINGS_KEY, count));
    }

    private static CompoundTag read(ItemStack stack) {
        return stack.getOrDefault(DataComponents.CUSTOM_DATA, CustomData.EMPTY).copyTag();
    }
}
