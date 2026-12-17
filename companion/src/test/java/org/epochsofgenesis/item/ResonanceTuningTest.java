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

    @Test void theDimensionIdsOfTheShippedModsMapToTheirRealms() {
        // Ids read from the dimension JSONs of the pinned jars.
        String[][] ids = {
            {"tropicraft:tropics", "tropics"}, {"voidscape:void", "voidscape"}, {"aether:the_aether", "aether"},
            {"chronodawn:chronodawn", "chrono_dawn"}, {"deeperdarker:otherside", "otherside"},
            {"divinerpg:iceika", "iceika"}, {"divinerpg:arcana", "arcana"}, {"eternal_starlight:starlight", "eternal_starlight"},
            {"the_bumblezone:the_bumblezone", "bumblezone"}, {"astral_dimension:astral_dimension", "astral"},
            {"create_abyss:abyss", "abyss"}, {"divinerpg:vethea", "vethea"}, {"divinerpg:mortum", "divine_twilight"},
            {"divinerpg:eden", "divine_twilight"}, {"divinerpg:wildwood", "divine_twilight"}, {"twilightforest:twilight_forest", "twilight_forest"},
        };
        for (String[] pair : ids) {
            assertEquals(Optional.of(pair[1]), ResonanceTuning.realmOf(pair[0]), pair[0]);
        }
    }

    @Test void unknownDimensionsAreNotRealms() {
        assertTrue(ResonanceTuning.realmOf("somemod:mining_world").isEmpty());
        assertTrue(ResonanceTuning.realmOf("nonsense").isEmpty());
    }
}
