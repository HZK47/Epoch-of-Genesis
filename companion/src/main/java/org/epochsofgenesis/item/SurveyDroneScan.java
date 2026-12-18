package org.epochsofgenesis.item;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Map;

/** Pure parts of the Survey Drone (ITM-001, AD-060): the 512-block area, the Era gate and the report ranking. */
public final class SurveyDroneScan {
    public static final int ERA = 6;
    public static final int CHUNK_SPAN = 32;
    public static final int AREA_BLOCKS = CHUNK_SPAN * 16;
    public static final int COOLDOWN_TICKS = 6000;
    public static final int REPORT_LINES = 12;

    private SurveyDroneScan() {}

    /** The most plentiful ores first, ties broken by id, trimmed to {@link #REPORT_LINES}. */
    public static List<Map.Entry<String, Integer>> top(Map<String, Integer> counts) {
        List<Map.Entry<String, Integer>> rows = new ArrayList<>(counts.entrySet());
        rows.sort(Comparator.<Map.Entry<String, Integer>>comparingInt(Map.Entry::getValue).reversed()
                .thenComparing(Map.Entry::getKey));
        return rows.size() > REPORT_LINES ? rows.subList(0, REPORT_LINES) : rows;
    }

    /** First chunk coordinate of the span centred on a chunk. */
    public static int firstChunk(int centreChunk) {
        return centreChunk - CHUNK_SPAN / 2;
    }
}
