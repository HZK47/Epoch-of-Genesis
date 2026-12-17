package org.epochsofgenesis.block;

/**
 * Arcane Dynamo numbers (ENG-003, AD-046 agent default): 200 FE of raw energy per Ars Nouveau Source with 10%
 * conversion loss, up to 100 Source a second, a 360k FE buffer and 20k FE per tick of output.
 */
public final class ArcaneDynamoRules {
    public static final int RAW_FE_PER_SOURCE = 200;
    public static final int LOSS_PERCENT = 10;
    public static final int NET_FE_PER_SOURCE = RAW_FE_PER_SOURCE * (100 - LOSS_PERCENT) / 100;
    public static final int MAX_SOURCE_PER_SECOND = 100;
    public static final int CAPACITY_FE = 360_000;
    public static final int OUTPUT_PER_TICK = 20_000;
    public static final long PULL_INTERVAL_TICKS = 20L;

    private ArcaneDynamoRules() {}

    public static int feFor(int source) {
        return Math.max(0, source) * NET_FE_PER_SOURCE;
    }

    /** How much Source to ask for so the result still fits in the buffer. */
    public static int sourceToPull(int storedFe) {
        int freeFe = Math.max(0, CAPACITY_FE - storedFe);
        return Math.min(MAX_SOURCE_PER_SECOND, freeFe / NET_FE_PER_SOURCE);
    }
}
