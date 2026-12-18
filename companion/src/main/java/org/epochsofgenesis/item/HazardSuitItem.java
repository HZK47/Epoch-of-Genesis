package org.epochsofgenesis.item;

import net.minecraft.core.Holder;
import net.minecraft.world.item.ArmorItem;
import net.minecraft.world.item.ArmorMaterial;
import org.epochsofgenesis.combat.HazardKind;

/** A chest-slot Hazard Suit (AD-058) for one {@link HazardKind}; its FE buffer is the {@code cdg:energy} component. */
public final class HazardSuitItem extends ArmorItem {
    public static final int CAPACITY_FE = 1_000_000;
    /** FE drawn each second a powered suit counters an active hazard. */
    public static final int DRAIN_FE_PER_SECOND = 1_000;

    private final HazardKind kind;

    public HazardSuitItem(HazardKind kind, Holder<ArmorMaterial> material, Properties properties) {
        super(material, Type.CHESTPLATE, properties);
        this.kind = kind;
    }

    public HazardKind kind() {
        return kind;
    }
}
