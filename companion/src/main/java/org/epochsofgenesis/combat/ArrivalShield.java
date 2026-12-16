package org.epochsofgenesis.combat;

import java.util.HashMap;
import java.util.Map;
import java.util.UUID;

/**
 * Arrival shield state (SHD-001), pure logic. A player is shielded on login, respawn and dimension
 * change until the first movement key, jump, attack, item use or opened container, or until the
 * timeout, whichever comes first. Camera turning never lifts it. Respawn and dimension change do not
 * grant the shield within a combat window of the last combat damage; login always does.
 *
 * <p>Time is a caller-supplied game tick. Immunity, no hitbox, no physics and mob blindness are
 * adapter work: this class only answers "is the shield up".
 */
public final class ArrivalShield {
    public enum Arrival { LOGIN, RESPAWN, DIMENSION_CHANGE }

    public enum Action { MOVE_KEY, JUMP, ATTACK, USE_ITEM, OPEN_CONTAINER, CAMERA_TURN }

    public record Config(int timeoutTicks, int combatWindowTicks) {
        public static final Config DEFAULTS = new Config(60 * 20, 15 * 20);

        public Config {
            if (timeoutTicks < 0 || combatWindowTicks < 0) {
                throw new IllegalArgumentException("negative shield config: " + timeoutTicks + ", " + combatWindowTicks);
            }
        }
    }

    private final Config config;
    private final Map<UUID, Long> shieldedUntil = new HashMap<>();
    private final Map<UUID, Long> lastCombatDamage = new HashMap<>();

    public ArrivalShield(Config config) {
        this.config = config;
    }

    public void recordCombatDamage(UUID player, long now) {
        lastCombatDamage.put(player, now);
    }

    /** Returns true when the shield was raised for this arrival. */
    public boolean arrive(UUID player, Arrival arrival, long now) {
        if (arrival != Arrival.LOGIN) {
            Long last = lastCombatDamage.get(player);
            if (last != null && now - last < config.combatWindowTicks()) {
                shieldedUntil.remove(player);
                return false;
            }
        }
        shieldedUntil.put(player, now + config.timeoutTicks());
        return true;
    }

    /** Applies a player action; any listed action except camera turning lifts the shield. */
    public void onAction(UUID player, Action action) {
        if (action != Action.CAMERA_TURN) {
            shieldedUntil.remove(player);
        }
    }

    public boolean isShielded(UUID player, long now) {
        Long until = shieldedUntil.get(player);
        if (until == null) {
            return false;
        }
        if (now >= until) {
            shieldedUntil.remove(player);
            return false;
        }
        return true;
    }

    public void forget(UUID player) {
        shieldedUntil.remove(player);
        lastCombatDamage.remove(player);
    }
}
