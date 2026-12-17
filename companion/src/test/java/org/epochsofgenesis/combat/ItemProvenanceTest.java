package org.epochsofgenesis.combat;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.Optional;
import org.junit.jupiter.api.Test;

final class ItemProvenanceTest {
    @Test void untaggedIsNaturalAndLegal() {
        assertEquals(Optional.of(ItemProvenance.NATURAL), ItemProvenance.parse(null));
        assertTrue(ItemProvenance.NATURAL.tournamentLegal());
    }

    @Test void replicatedAndSyntheticAreBanned() {
        assertFalse(ItemProvenance.REPLICATED.tournamentLegal());
        assertFalse(ItemProvenance.SYNTHETIC.tournamentLegal());
    }

    @Test void tagRoundTripsAndMalformedIsRejected() {
        for (ItemProvenance p : ItemProvenance.values()) {
            assertEquals(Optional.of(p), ItemProvenance.parse(p.tagValue()));
        }
        assertEquals(Optional.empty(), ItemProvenance.parse("Replicated"));
        assertEquals(Optional.empty(), ItemProvenance.parse(""));
    }

    @Test void combineNeverLaundersToNatural() {
        assertEquals(ItemProvenance.REPLICATED,
                ItemProvenance.combine(ItemProvenance.NATURAL, ItemProvenance.REPLICATED));
        assertEquals(ItemProvenance.SYNTHETIC,
                ItemProvenance.combine(ItemProvenance.SYNTHETIC, ItemProvenance.REPLICATED));
        assertEquals(ItemProvenance.NATURAL,
                ItemProvenance.combine(ItemProvenance.NATURAL, ItemProvenance.NATURAL));
    }
}
