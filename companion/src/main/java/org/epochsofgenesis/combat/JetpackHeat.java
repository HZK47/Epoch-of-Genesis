package org.epochsofgenesis.combat;

import java.util.HashMap;
import java.util.Map;
import java.util.UUID;

/**
 * Pure jetpack overheat model (PVP-007): flying for {@code overheatSeconds} while combat-locked
 * overheats the jetpack, which then cannot be used for {@code lockoutSeconds}. Heat cools at
 * twice the build rate whenever the player is not flying in combat. Time is supplied in ticks;
 * state is in memory only and cleared on logout.
 */
public final class JetpackHeat {
    private static final int TICKS_PER_SECOND = 20;

    /** Spec: overheat after 30 s of flight in combat. The lockout length is an agent default. */
    public record Config(int overheatSeconds, int lockoutSeconds) {
        public static final Config DEFAULTS = new Config(30, 10);

        public Config {
            if (overheatSeconds <= 0 || lockoutSeconds < 0) {
                throw new IllegalArgumentException("overheatSeconds must be > 0 and lockoutSeconds >= 0");
            }
        }
    }

    private static final class State {
        long heatTicks;
        long lockedUntil;
        long lastTick = Long.MIN_VALUE;
    }

    private final Config config;
    private final Map<UUID, State> states = new HashMap<>();

    public JetpackHeat(Config config) {
        this.config = config;
    }

    /**
     * Advances one observation and returns whether the jetpack may thrust now. Call once per
     * tick (or per sampled tick; elapsed time since the previous call is used).
     */
    public boolean tick(UUID player, boolean flying, boolean inCombat, long nowTick) {
        State s = states.computeIfAbsent(player, k -> new State());
        long dt = s.lastTick == Long.MIN_VALUE ? 1 : Math.max(0, nowTick - s.lastTick);
        s.lastTick = nowTick;
        long limit = (long) config.overheatSeconds() * TICKS_PER_SECOND;
        if (flying && inCombat && nowTick >= s.lockedUntil) {
            s.heatTicks = Math.min(limit, s.heatTicks + dt);
            if (s.heatTicks >= limit) {
                s.lockedUntil = nowTick + (long) config.lockoutSeconds() * TICKS_PER_SECOND;
                s.heatTicks = 0;
                return false;
            }
        } else {
            s.heatTicks = Math.max(0, s.heatTicks - 2 * dt);
        }
        return nowTick >= s.lockedUntil;
    }

    public boolean isOverheated(UUID player, long nowTick) {
        State s = states.get(player);
        return s != null && nowTick < s.lockedUntil;
    }

    public void forget(UUID player) {
        states.remove(player);
    }
}
