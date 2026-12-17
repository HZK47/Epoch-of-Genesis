package org.epochsofgenesis.item;

import java.util.Optional;
import net.minecraft.core.component.DataComponents;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.component.CustomData;
import org.epochsofgenesis.combat.ItemProvenance;

/**
 * Reads and writes the provenance tag (PVP-010) in an item's custom data. Machine recipes that
 * replicate or synthesize items set {@link ItemProvenance#TAG_KEY} directly in their output components;
 * this class is the one place that interprets it.
 */
public final class ProvenanceTags {
    private ProvenanceTags() {}

    /** The stack's provenance; a malformed tag reads as empty so it is never silently natural. */
    public static Optional<ItemProvenance> of(ItemStack stack) {
        var tag = stack.getOrDefault(DataComponents.CUSTOM_DATA, CustomData.EMPTY).copyTag();
        return ItemProvenance.parse(tag.contains(ItemProvenance.TAG_KEY) ? tag.getString(ItemProvenance.TAG_KEY) : null);
    }

    public static void stamp(ItemStack stack, ItemProvenance provenance) {
        CustomData.update(DataComponents.CUSTOM_DATA, stack, tag -> tag.putString(ItemProvenance.TAG_KEY, provenance.tagValue()));
    }

    public static boolean tournamentLegal(ItemStack stack) {
        return of(stack).map(ItemProvenance::tournamentLegal).orElse(false);
    }
}
