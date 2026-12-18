package org.epochsofgenesis.item;

/** Pure formatting for the Colony Ledger (ITM-001, AD-062): one report line per colony. */
public final class ColonyLedgerLines {
    public static final int ERA = 2;

    private ColonyLedgerLines() {}

    public static String line(String name, int id, int citizens, int maxCitizens, int x, int y, int z) {
        return " #" + id + " " + name + ": " + citizens + "/" + maxCitizens + " citizens at " + x + " " + y + " " + z;
    }
}
