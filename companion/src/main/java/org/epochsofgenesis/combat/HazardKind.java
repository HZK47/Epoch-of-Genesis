package org.epochsofgenesis.combat;

/** The hazard meters that have a realm source so far (AD-043, AD-044, AD-045). The Void meter is AD-050; End edges are not mapped to a realm yet. */
public enum HazardKind {
    HEAT("nether"),
    COLD("iceika"),
    SOUND("otherside"),
    PRESSURE("abyss"),
    DARKNESS("undergarden"),
    CORRUPTION("voidscape"),
    TEMPORAL("chrono_dawn"),
    VOID("voidscape");

    private final String realm;

    HazardKind(String realm) {
        this.realm = realm;
    }

    /** The realm id (see {@code RealmGems}) whose dimension exposes players to this hazard. */
    public String realm() {
        return realm;
    }

    public String key() {
        return "cdg_hazard_" + name().toLowerCase(java.util.Locale.ROOT);
    }

    /** AD-052: the outer End islands (more than 1,000 blocks from the origin) are the End edge. */
    public static boolean isEndEdge(boolean inEnd, double x, double z) {
        return inEnd && x * x + z * z > 1000.0D * 1000.0D;
    }
}
