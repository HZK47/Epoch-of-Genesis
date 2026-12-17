package org.epochsofgenesis.item;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.EnumSet;
import org.junit.jupiter.api.Test;

class RealmGemsTest {
    @Test void sixteenRealmsEachHaveAnElement() {
        assertEquals(16, RealmGems.REALMS.size());
        assertEquals(16, RealmGems.REALM_ELEMENTS.size());
    }

    @Test void allSevenElementsAreCarriedByAtLeastOneRealm() {
        assertEquals(EnumSet.allOf(RealmGems.Element.class), EnumSet.copyOf(RealmGems.REALM_ELEMENTS.values()));
    }

    @Test void documentedNativeElementsAreKept() {
        assertEquals(RealmGems.Element.FIRE, RealmGems.REALM_ELEMENTS.get("nether"));
        assertEquals(RealmGems.Element.FROST, RealmGems.REALM_ELEMENTS.get("iceika"));
        assertEquals(RealmGems.Element.TEMPORAL, RealmGems.REALM_ELEMENTS.get("chrono_dawn"));
        assertEquals(RealmGems.Element.SONIC, RealmGems.REALM_ELEMENTS.get("otherside"));
        assertEquals(RealmGems.Element.VOID, RealmGems.REALM_ELEMENTS.get("voidscape"));
    }
}
