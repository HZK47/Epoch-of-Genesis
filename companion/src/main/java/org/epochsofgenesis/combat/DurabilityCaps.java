package org.epochsofgenesis.combat;

/** CAP-009 (first slice, AD-067): which stacks lose their unbreakable flag. Pure so it is unit tested. */
public final class DurabilityCaps {
    private DurabilityCaps() {
    }

    /** A damageable, unbreakable stack held by a survival or adventure player is made breakable again. */
    public static boolean shouldStripUnbreakable(boolean damageable, boolean unbreakable, boolean creative) {
        return damageable && unbreakable && !creative;
    }
}
