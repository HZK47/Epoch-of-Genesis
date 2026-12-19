package org.epochsofgenesis.combat;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.List;
import org.junit.jupiter.api.Test;

class BossArenasTest {
    private static final String ENTRY = "dragon|minecraft:the_end|-10,60,-10|10,90,10|0.5,61,12.5";

    @Test
    void findsTheArenaAroundAPoint() {
        BossArenas arenas = BossArenas.parse(List.of(ENTRY));
        BossArenas.Arena a = arenas.at("minecraft:the_end", 10.9, 90.5, -10).orElseThrow();
        assertEquals("dragon", a.id());
        assertEquals(12.5, a.entranceZ());
    }

    @Test
    void outsideOrOtherDimensionIsNotInside() {
        BossArenas arenas = BossArenas.parse(List.of(ENTRY));
        assertFalse(arenas.at("minecraft:overworld", 0, 70, 0).isPresent());
        assertFalse(arenas.at("minecraft:the_end", 11.1, 70, 0).isPresent());
    }

    @Test
    void swappedCornersAreNormalised() {
        BossArenas arenas = BossArenas.parse(List.of("a|d|5,5,5|0,0,0|1,1,1"));
        assertTrue(arenas.at("d", 2, 2, 2).isPresent());
    }

    @Test
    void malformedEntriesAreSkipped() {
        BossArenas arenas = BossArenas.parse(List.of("x", "a|d|1,2|3,4,5|0,0,0", "a|d|1,2,z|3,4,5|0,0,0", ENTRY));
        assertEquals(1, arenas.size());
    }
}
