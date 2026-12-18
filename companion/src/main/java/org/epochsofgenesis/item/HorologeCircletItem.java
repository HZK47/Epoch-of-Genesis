package org.epochsofgenesis.item;

import net.minecraft.core.Holder;
import net.minecraft.world.item.ArmorItem;
import net.minecraft.world.item.ArmorMaterial;

/**
 * Horologe Circlet (AD-059): helmet-slot gear that cuts the Temporal drift meter's rise by
 * {@link #TEMPORAL_RISE_REDUCTION} (the design doc: gear cuts a hazard's fill rate by 50%).
 */
public final class HorologeCircletItem extends ArmorItem {
    public static final double TEMPORAL_RISE_REDUCTION = 0.5D;

    public HorologeCircletItem(Holder<ArmorMaterial> material, Properties properties) {
        super(material, Type.HELMET, properties);
    }
}
