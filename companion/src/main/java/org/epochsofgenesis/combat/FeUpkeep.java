package org.epochsofgenesis.combat;

/** CAP-009 (AD-085): pure rule for powered tools that pay FE per use instead of wearing down. */
public final class FeUpkeep {
    private FeUpkeep() {}

    /** True when the tool paid the whole upkeep and the wear of this use should be cancelled. */
    public static boolean covered(int extracted, int cost) {
        return cost > 0 && extracted >= cost;
    }
}
