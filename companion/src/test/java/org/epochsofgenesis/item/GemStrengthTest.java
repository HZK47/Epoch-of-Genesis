package org.epochsofgenesis.item;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.Optional;
import org.junit.jupiter.api.Test;

class GemStrengthTest {
    @Test void fullInItsOwnRealm() {
        assertEquals(1.0, GemStrength.multiplier("nether", Optional.empty(), Optional.of("nether")));
    }

    @Test void halfElsewhereAndOutsideEveryRealm() {
        assertEquals(0.5, GemStrength.multiplier("nether", Optional.empty(), Optional.of("aether")));
        assertEquals(0.5, GemStrength.multiplier("nether", Optional.empty(), Optional.empty()));
    }

    @Test void tuningMovesTheFullStrengthRealm() {
        assertEquals(1.0, GemStrength.multiplier("nether", Optional.of("aether"), Optional.of("aether")));
        assertEquals(0.5, GemStrength.multiplier("nether", Optional.of("aether"), Optional.of("nether")));
    }
}
