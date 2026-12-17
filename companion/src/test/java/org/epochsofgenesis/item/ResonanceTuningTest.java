package org.epochsofgenesis.item;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.Optional;
import org.junit.jupiter.api.Test;

class ResonanceTuningTest {
    @Test void netherIsTheOnlyVanillaRealm() {
        assertEquals(Optional.of("nether"), ResonanceTuning.realmOf("minecraft:the_nether"));
        assertTrue(ResonanceTuning.realmOf("minecraft:overworld").isEmpty());
        assertTrue(ResonanceTuning.realmOf("minecraft:the_end").isEmpty());
    }

    @Test void modRealmsMatchByNamespaceOrPathIgnoringUnderscores() {
        assertEquals(Optional.of("twilight_forest"), ResonanceTuning.realmOf("twilightforest:twilight_forest"));
        assertEquals(Optional.of("undergarden"), ResonanceTuning.realmOf("undergarden:undergarden"));
        assertEquals(Optional.of("aether"), ResonanceTuning.realmOf("aether:the_aether".replace("the_", "")));
    }

    @Test void unknownDimensionsAreNotRealms() {
        assertTrue(ResonanceTuning.realmOf("somemod:mining_world").isEmpty());
        assertTrue(ResonanceTuning.realmOf("nonsense").isEmpty());
    }
}
