package org.epochsofgenesis.item;

import java.util.Optional;

/** Pure rules of the Resonance Tuner (ITM-001, Era V): which realm a dimension id belongs to. */
public final class ResonanceTuning {
    public static final int ERA = 5;
    public static final String TUNED_KEY = "cdg_tuned_realm";

    /** The DivineRPG dimensions that make up the Divine Twilight realm (dimension JSONs of divinerpg 1.10.10). */
    private static final java.util.Set<String> DIVINE_TWILIGHT_DIMENSIONS =
            java.util.Set.of("eden", "wildwood", "apalachia", "skythern", "mortum");

    private ResonanceTuning() {}

    /**
     * The realm gem name for a dimension id such as {@code undergarden:undergarden}, or empty when the
     * dimension is not an Eye-bearing realm. Matching ignores underscores, so {@code twilightforest}
     * finds {@code twilight_forest}; the Nether is the one vanilla realm.
     */
    public static Optional<String> realmOf(String dimensionId) {
        if ("minecraft:the_nether".equals(dimensionId)) {
            return Optional.of("nether");
        }
        int colon = dimensionId.indexOf(':');
        if (colon < 0) {
            return Optional.empty();
        }
        String namespace = squash(dimensionId.substring(0, colon));
        String path = squash(dimensionId.substring(colon + 1));
        if ("divinerpg".equals(namespace) && DIVINE_TWILIGHT_DIMENSIONS.contains(path)) {
            return Optional.of("divine_twilight");
        }
        for (String realm : RealmGems.REALMS) {
            String key = squash(realm);
            if (!"minecraft".equals(namespace) && (key.equals(namespace) || key.equals(path))) {
                return Optional.of(realm);
            }
        }
        return Optional.empty();
    }

    /** Drops underscores, a leading "the" and a trailing "dimension" so real ids such as the_bumblezone and astral_dimension match. */
    private static String squash(String value) {
        String out = value.replace("_", "");
        if (out.startsWith("the") && out.length() > 3) {
            out = out.substring(3);
        }
        if (out.endsWith("dimension") && out.length() > 9) {
            out = out.substring(0, out.length() - 9);
        }
        return out;
    }
}
