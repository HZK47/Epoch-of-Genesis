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
}
