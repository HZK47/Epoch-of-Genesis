package org.epochsofgenesis.combat;

import java.util.HashMap;
import java.util.Map;
import java.util.UUID;

/**
 * Diminishing returns for control effects (PVP-008), pure logic. After a root, freeze or stun, the
 * next one lasts half as long, then the target is immune for a while. Time is a caller-supplied game
 * tick, never a clock, and one entity's state is independent of every other's.
 *
 * <p>Interpretations the specification does not state (agent defaults): the immunity starts when the
 * halved effect ends; a chain is forgotten when no control effect has been active for
 * {@code immunityTicks} (so a stun, a long pause and another stun is a fresh first stun); all three
 * effect kinds share one chain per entity.
 */
public final class ControlFade {
    public record Config(double repeatFactor, int immunityTicks) {
        public static final Config DEFAULTS = new Config(0.5D, 4 * 20);

        public Config {
            if (!(repeatFactor > 0.0D && repeatFactor <= 1.0D) || immunityTicks < 0) {
                throw new IllegalArgumentException("invalid control fade config: " + repeatFactor + ", " + immunityTicks);
            }
        }
    }

    private static final class Chain {
        int stage; // 0 none, 1 after a full effect, 2 after the halved effect
        long activeUntil = Long.MIN_VALUE;
        long immuneUntil = Long.MIN_VALUE;
    }

    private final Config config;
    private final Map<UUID, Chain> chains = new HashMap<>();

    public ControlFade(Config config) {
        this.config = config;
    }

    /**
     * The duration, in ticks, that a control effect of {@code requestedTicks} actually lasts when it
     * lands on {@code entity} at {@code now}; 0 means the target is immune and the effect is refused.
     */
    public int apply(UUID entity, long now, int requestedTicks) {
        if (requestedTicks <= 0) {
            return 0;
        }
        Chain chain = chains.computeIfAbsent(entity, id -> new Chain());
        if (now < chain.immuneUntil) {
            return 0;
        }
        if (chain.stage == 2) {
            chain.stage = 0; // the immunity has run out: a new chain begins
        } else if (chain.stage == 1 && now >= chain.activeUntil + config.immunityTicks()) {
            chain.stage = 0; // the first effect is long over: forgotten
        }
        int granted = chain.stage == 0
                ? requestedTicks
                : Math.max(1, (int) Math.round(requestedTicks * config.repeatFactor()));
        chain.stage++;
        chain.activeUntil = now + granted;
        if (chain.stage == 2) {
            chain.immuneUntil = chain.activeUntil + config.immunityTicks();
        }
        return granted;
    }

    public void forget(UUID entity) {
        chains.remove(entity);
    }
}
