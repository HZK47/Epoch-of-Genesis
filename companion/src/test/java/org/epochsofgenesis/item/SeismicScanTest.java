package org.epochsofgenesis.item;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.List;
import org.junit.jupiter.api.Test;

class SeismicScanTest {
    @Test void cubeIsNineWide() {
        assertEquals(9, SeismicScan.cubeEdge());
    }

    @Test void talliesAndSortsByBlockId() {
        var counts = SeismicScan.tally(List.of("minecraft:iron_ore", "minecraft:coal_ore", "minecraft:iron_ore"));
        assertEquals(2, counts.get("minecraft:iron_ore"));
        assertEquals(List.of("minecraft:coal_ore", "minecraft:iron_ore"), List.copyOf(counts.keySet()));
    }

    @Test void noOresGivesAnEmptyTally() {
        assertTrue(SeismicScan.tally(List.of()).isEmpty());
    }
}
