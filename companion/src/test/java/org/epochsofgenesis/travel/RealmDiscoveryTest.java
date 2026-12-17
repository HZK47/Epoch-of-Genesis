package org.epochsofgenesis.travel;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.Set;
import java.util.UUID;
import org.junit.jupiter.api.Test;

final class RealmDiscoveryTest {
    private final RealmDiscovery d = new RealmDiscovery();
    private final UUID p = UUID.randomUUID();

    @Test void teleportingInDoesNotUnlock() {
        assertFalse(d.onEnterRealm(p, "iceika", false));
        assertFalse(d.canLink(p, "iceika"));
    }

    @Test void walkingInUnlocksOnce() {
        assertTrue(d.onEnterRealm(p, "iceika", true));
        assertFalse(d.onEnterRealm(p, "iceika", true));
        assertTrue(d.canLink(p, "iceika"));
    }

    @Test void unvisitedRealmsAreHiddenFromTheList() {
        d.onEnterRealm(p, "iceika", true);
        assertEquals(Set.of("iceika"), d.visibleRealms(p, Set.of("iceika", "vethea")));
    }

    @Test void saveAndLoadRoundTrips() {
        d.onEnterRealm(p, "vethea", true);
        RealmDiscovery e = new RealmDiscovery();
        e.load(p, d.saved(p));
        assertTrue(e.canLink(p, "vethea"));
        assertFalse(e.canLink(UUID.randomUUID(), "vethea"));
    }
}
