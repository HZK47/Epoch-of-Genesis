package org.epochsofgenesis.travel;

import org.epochsofgenesis.progression.EraRules;

/** The era in which each travel tier opens (TRV-001). Pure; the Relay Gate and Rift Anchor blocks do not exist yet. */
public final class TravelTiers {
    public static final int WAYSTONE_SAME_DIMENSION_ERA = 1;
    public static final int WAYSTONE_ANY_DIMENSION_ERA = EraRules.DIMENSIONAL_TRAVEL_ERA;
    public static final int RELAY_GATE_ERA = 3;
    public static final int RIFT_ANCHOR_ERA = 6;

    public enum Tier { WAYSTONE, RELAY_GATE, RIFT_ANCHOR }

    private TravelTiers() {}

    public static int openingEra(Tier tier) {
        return switch (tier) {
            case WAYSTONE -> WAYSTONE_SAME_DIMENSION_ERA;
            case RELAY_GATE -> RELAY_GATE_ERA;
            case RIFT_ANCHOR -> RIFT_ANCHOR_ERA;
        };
    }

    public static boolean available(Tier tier, int era) {
        return EraRules.reached(era, openingEra(tier));
    }
}
