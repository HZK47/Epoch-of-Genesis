package org.epochsofgenesis.combat;

import java.util.Map;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;

/**
 * Tracks healing per entity in one-second (20 tick) windows so {@link CombatCaps#allowHeal}
 * can enforce the shared healing and life steal budget (CAP-007). In-memory only; callers must
 * invoke {@link #forget} when an entity leaves so the map stays bounded.
 */
public final class HealBudget {
    private static final long WINDOW_TICKS = 20L;

    private record Window(long startTick, double healed) {}

    private final CombatCaps caps;
    private final Map<UUID, Window> windows = new ConcurrentHashMap<>();

    public HealBudget(CombatCaps caps) {
        this.caps = caps;
    }

    /** Returns the amount of {@code requested} that may be applied now and records it. */
    public double apply(UUID entity, double requested, double maxHealth, long nowTick) {
        double[] granted = new double[1];
        windows.compute(entity, (id, w) -> {
            Window current = (w == null || nowTick - w.startTick() >= WINDOW_TICKS || nowTick < w.startTick())
                    ? new Window(nowTick, 0.0D) : w;
            granted[0] = caps.allowHeal(requested, maxHealth, current.healed());
            return new Window(current.startTick(), current.healed() + granted[0]);
        });
        return granted[0];
    }

    public void forget(UUID entity) {
        windows.remove(entity);
    }
}
