package org.epochsofgenesis.block;

import net.minecraft.world.entity.player.Inventory;
import net.minecraft.world.inventory.AnvilMenu;
import net.minecraft.world.inventory.ContainerLevelAccess;

/** A vanilla anvil menu that remembers which anvil tier hosts it (ANV-001). */
public final class TierAnvilMenu extends AnvilMenu {
    private final int tier;

    public TierAnvilMenu(int id, Inventory inventory, ContainerLevelAccess access, int tier) {
        super(id, inventory, access);
        this.tier = tier;
    }

    public int tier() {
        return tier;
    }
}
