package org.epochsofgenesis.item;

import java.util.Optional;

/** Pure rule of GEM-002: a realm gem works at full strength in its own (or tuned) realm and at half elsewhere. */
public final class GemStrength {
    public static final double FULL = 1.0;
    public static final double OFF_REALM = 0.5;

    private GemStrength() {}

    /**
     * @param gemRealm the realm the gem was found in
     * @param tunedRealm the realm a Resonance Tuner set on it, if any (replaces the home realm)
     * @param currentRealm the realm the wearer stands in, empty outside every realm
     */
    public static double multiplier(String gemRealm, Optional<String> tunedRealm, Optional<String> currentRealm) {
        String attuned = tunedRealm.orElse(gemRealm);
        return currentRealm.filter(attuned::equals).isPresent() ? FULL : OFF_REALM;
    }
}
