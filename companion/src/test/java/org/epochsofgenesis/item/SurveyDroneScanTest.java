package org.epochsofgenesis.item;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.HashMap;
import java.util.Map;
import org.junit.jupiter.api.Test;

class SurveyDroneScanTest {
    @Test void theAreaIsFiveHundredAndTwelveBlocksWide() {
        assertEquals(512, SurveyDroneScan.AREA_BLOCKS);
        assertEquals(-16, SurveyDroneScan.firstChunk(0));
        assertEquals(84, SurveyDroneScan.firstChunk(100));
    }

    @Test void theReportListsTheMostPlentifulOresFirstAndIsTrimmed() {
        Map<String, Integer> counts = new HashMap<>();
        for (int i = 0; i < 20; i++) {
            counts.put(String.format("mod:ore_%02d", i), 100 + i);
        }
        counts.put("mod:tie_a", 119);
        var top = SurveyDroneScan.top(counts);
        assertEquals(SurveyDroneScan.REPORT_LINES, top.size());
        assertEquals("mod:ore_19", top.get(0).getKey());
        assertEquals("mod:tie_a", top.get(1).getKey());
        assertEquals("mod:ore_18", top.get(2).getKey());
    }
}
