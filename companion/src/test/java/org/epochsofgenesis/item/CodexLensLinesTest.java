package org.epochsofgenesis.item;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import org.junit.jupiter.api.Test;

class CodexLensLinesTest {
    @Test
    void modTagsComeBeforeVanillaAndTheListIsCapped() {
        List<String> picked = CodexLensLines.pickTags(List.of(
                "minecraft:mineable/pickaxe", "c:ores", "minecraft:base_stone_overworld", "c:stone", "a:x", "c:a", "c:b", "c:z"));
        assertEquals(CodexLensLines.MAX_TAGS, picked.size());
        assertEquals(List.of("a:x", "c:a", "c:b", "c:ores", "c:stone", "c:z"), picked);
    }

    @Test
    void hiddenCountNeverGoesNegative() {
        assertEquals(0, CodexLensLines.hidden(3));
        assertEquals(2, CodexLensLines.hidden(8));
    }
}
