package org.epochsofgenesis.combat;

/**
 * A gadget with a few charges that come back one at a time (Cleanse Injector: three charges, 30 s recharge).
 * Immutable: each operation returns the new pool.
 */
public record ChargePool(int charges, long lastTick, int max, long periodTicks) {
    public static ChargePool full(int max, long periodTicks) {
        return new ChargePool(max, 0L, max, periodTicks);
    }

    /** Charges regained since {@code lastTick}; the recharge clock only runs while below the maximum. */
    public ChargePool refilled(long now) {
        if (charges >= max) {
            return new ChargePool(max, now, max, periodTicks);
        }
        long gained = Math.max(0L, (now - lastTick) / periodTicks);
        int total = (int) Math.min(max, charges + gained);
        long clock = total >= max ? now : lastTick + gained * periodTicks;
        return new ChargePool(total, clock, max, periodTicks);
    }

    /** Spends one charge at {@code now}; returns this pool unchanged (after refill) when none is left. */
    public ChargePool spent(long now) {
        ChargePool current = refilled(now);
        if (current.charges == 0) {
            return current;
        }
        long clock = current.charges == current.max ? now : current.lastTick;
        return new ChargePool(current.charges - 1, clock, max, periodTicks);
    }

    public boolean canSpend(long now) {
        return refilled(now).charges > 0;
    }
}
