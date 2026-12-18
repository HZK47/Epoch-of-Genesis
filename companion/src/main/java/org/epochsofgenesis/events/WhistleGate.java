package org.epochsofgenesis.events;

/** AD-083: pure rule for the Dragon Whistle's era gate (Dragon Mounts Remastered items {@code dmr:dragon_whistle*}). */
public final class WhistleGate {
    public static final int ERA = 5;
    public static final String NAMESPACE = "dmr";
    public static final String PREFIX = "dragon_whistle";

    private WhistleGate() {}

    /** True when the registry id is a Dragon Whistle. */
    public static boolean isWhistle(String namespace, String path) {
        return NAMESPACE.equals(namespace) && path.startsWith(PREFIX);
    }

    /** True when the whistle must not work yet. */
    public static boolean blocked(int era) {
        return era < ERA;
    }
}
