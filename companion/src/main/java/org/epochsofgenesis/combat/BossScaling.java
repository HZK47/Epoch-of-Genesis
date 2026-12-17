package org.epochsofgenesis.combat;

/**
 * Boss health scaling with the number of players in the fight (BOS-002). The spec calls the
 * formula a proposal to tune: health = base * (1 + perExtraPlayer * (players - 1)), capped.
 * Defaults (0.5 per extra player, cap 8 players counted) are agent defaults held in {@link Config}.
 */
public final class BossScaling {
    public record Config(double perExtraPlayer, int maxPlayersCounted) {
        public static final Config DEFAULTS = new Config(0.5D, 8);

        public Config {
            if (perExtraPlayer < 0.0D || maxPlayersCounted < 1) {
                throw new IllegalArgumentException("perExtraPlayer must be >= 0 and maxPlayersCounted >= 1");
            }
        }
    }

    private final Config config;

    public BossScaling(Config config) {
        this.config = config;
    }

    /** Health multiplier; a solo fight (or fewer) is 1.0, so it is never harder than a group's per-capita share. */
    public double healthMultiplier(int players) {
        int counted = Math.min(Math.max(players, 1), config.maxPlayersCounted());
        return 1.0D + config.perExtraPlayer() * (counted - 1);
    }

    public double scaledHealth(double baseHealth, int players) {
        return baseHealth * healthMultiplier(players);
    }

    /** Health each player has to chew through; never rises above the solo value for perExtraPlayer <= 1. */
    public double healthPerPlayer(double baseHealth, int players) {
        return scaledHealth(baseHealth, players) / Math.max(players, 1);
    }
}
