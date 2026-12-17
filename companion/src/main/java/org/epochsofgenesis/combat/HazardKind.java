package org.epochsofgenesis.combat;

/** The hazard meters that have a realm source so far (AD-043, AD-044, AD-045). Corruption, Temporal drift and Void are not built. */
public enum HazardKind {
    HEAT("nether"),
    COLD("iceika"),
    SOUND("otherside"),
    PRESSURE("abyss"),
    DARKNESS("undergarden");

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
}
