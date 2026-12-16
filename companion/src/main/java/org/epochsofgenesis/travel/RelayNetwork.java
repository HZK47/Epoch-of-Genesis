package org.epochsofgenesis.travel;

import java.util.List;

/** Picks the destination of a Relay Gate use (TRV-004): the next registered gate after this one, wrapping around. Pure. */
public final class RelayNetwork {
    private RelayNetwork() {}

    /** Index of the destination, or -1 when there is no other gate (or this gate is not registered). */
    public static int next(List<?> gates, Object here) {
        int at = gates.indexOf(here);
        if (at < 0 || gates.size() < 2) {
            return -1;
        }
        return (at + 1) % gates.size();
    }

    /** Destination index for a jump: the selected gate when it is valid and not this gate, else the next gate. */
    public static int choose(List<?> gates, Object here, int selected) {
        int at = gates.indexOf(here);
        if (at < 0 || gates.size() < 2) {
            return -1;
        }
        if (selected >= 0 && selected < gates.size() && selected != at) {
            return selected;
        }
        return next(gates, here);
    }

    /** The selection after a sneak-use: the gate after the current choice, never this gate. */
    public static int cycle(List<?> gates, Object here, int selected) {
        int at = gates.indexOf(here);
        int current = choose(gates, here, selected);
        if (current < 0) {
            return -1;
        }
        int step = (current + 1) % gates.size();
        return step == at ? (step + 1) % gates.size() : step;
    }
}
