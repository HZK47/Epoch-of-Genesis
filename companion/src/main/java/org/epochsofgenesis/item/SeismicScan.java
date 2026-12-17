package org.epochsofgenesis.item;

import java.util.List;
import java.util.Map;
import java.util.TreeMap;

/** Pure parts of the Seismic Charge (ITM-001): the 9x9x9 cube and the ore summary it reports. */
public final class SeismicScan {
    public static final int RADIUS = 4;
    public static final int ERA = 2;

    private SeismicScan() {}

    /** Ore counts keyed by block id, sorted by id so the report is stable. */
    public static Map<String, Integer> tally(List<String> oreIds) {
        Map<String, Integer> counts = new TreeMap<>();
        for (String id : oreIds) {
            counts.merge(id, 1, Integer::sum);
        }
        return counts;
    }

    public static int cubeEdge() {
        return RADIUS * 2 + 1;
    }
}
