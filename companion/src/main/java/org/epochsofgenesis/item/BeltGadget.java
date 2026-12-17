package org.epochsofgenesis.item;

import net.minecraft.server.level.ServerPlayer;

/** A utility gadget that can be fired from the Gadget Belt as well as from the hand (GAD-006). */
public interface BeltGadget {
    /** Fires the gadget for the player; returns true if it fired (FE paid, Heat added). */
    boolean activate(ServerPlayer user);
}
