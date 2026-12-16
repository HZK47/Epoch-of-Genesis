package org.epochsofgenesis.combat;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Optional;
import java.util.function.Predicate;

/**
 * Gadget Belt contents (GAD-001) and the no-stacking rule (GAD-003). Pure logic, no NeoForge types.
 *
 * <p>The belt has 4 slots, 5 for the Artificer, and at most 3 of them may hold defence gadgets. Two
 * gadgets of the same kind never add up: the strongest (highest tier) that is ready works, and a
 * weaker one only takes over while the stronger one recharges or is out of FE.
 */
public final class GadgetLoadout {
    public static final int BELT_SLOTS = 4;
    public static final int ARTIFICER_BELT_SLOTS = 5;
    public static final int MAX_DEFENCE_GADGETS = 3;

    public enum Kind { WARD, NULLIFIER, DAMPENER, PURIFIER_COIL, THERMAL_VEIL, OTHER }

    /** A belt item. {@code defence} marks gadgets that count towards the defence limit. */
    public record Gadget(Kind kind, int tier, boolean defence) {
        public Gadget {
            if (tier < 1) {
                throw new IllegalArgumentException("tier must be at least 1: " + tier);
            }
        }
    }

    public enum AddResult { ADDED, BELT_FULL, DEFENCE_LIMIT }

    private final int slots;
    private final List<Gadget> gadgets = new ArrayList<>();

    public GadgetLoadout(boolean artificer) {
        this.slots = artificer ? ARTIFICER_BELT_SLOTS : BELT_SLOTS;
    }

    public AddResult tryAdd(Gadget gadget) {
        if (gadgets.size() >= slots) {
            return AddResult.BELT_FULL;
        }
        if (gadget.defence() && defenceCount() >= MAX_DEFENCE_GADGETS) {
            return AddResult.DEFENCE_LIMIT;
        }
        gadgets.add(gadget);
        return AddResult.ADDED;
    }

    public boolean remove(Gadget gadget) {
        return gadgets.remove(gadget);
    }

    public int defenceCount() {
        return (int) gadgets.stream().filter(Gadget::defence).count();
    }

    public List<Gadget> contents() {
        return List.copyOf(gadgets);
    }

    /**
     * The gadget of {@code kind} that works right now: the highest tier among those {@code ready}
     * (recharged, powered, not shut down). Empty when none of that kind is ready.
     */
    public Optional<Gadget> active(Kind kind, Predicate<Gadget> ready) {
        return gadgets.stream()
                .filter(g -> g.kind() == kind && ready.test(g))
                .max(Comparator.comparingInt(Gadget::tier));
    }
}
