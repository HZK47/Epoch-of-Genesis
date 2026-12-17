package org.epochsofgenesis.combat;

import java.util.ArrayList;
import java.util.List;

/** Which continuous utility gadgets a player has switched on, packed into an int by {@link UtilityGadget} ordinal. */
public final class ToggleBits {
    private ToggleBits() {}

    public static boolean isOn(int mask, UtilityGadget gadget) {
        return (mask & (1 << gadget.ordinal())) != 0;
    }

    public static int toggled(int mask, UtilityGadget gadget) {
        return mask ^ (1 << gadget.ordinal());
    }

    public static int with(int mask, UtilityGadget gadget, boolean on) {
        return on ? mask | (1 << gadget.ordinal()) : mask & ~(1 << gadget.ordinal());
    }

    public static List<UtilityGadget> active(int mask) {
        List<UtilityGadget> on = new ArrayList<>();
        for (UtilityGadget gadget : UtilityGadget.values()) {
            if (isOn(mask, gadget)) {
                on.add(gadget);
            }
        }
        return on;
    }
}
