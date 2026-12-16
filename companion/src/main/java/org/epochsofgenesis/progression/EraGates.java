package org.epochsofgenesis.progression;

import java.util.Map;
import java.util.Optional;

/**
 * Era gate routes (RTE-001). Every gate has at least two routes; completing any one of them lifts the world to
 * that gate's era, but only when the world is already in the previous era. Pure. A route is completed by a
 * quest reward, a KubeJS script or an administrator through {@code /cdg era route <id>}; detecting the
 * underlying machine, colony or boss event is not part of this class (AD-015).
 */
public final class EraGates {
    /** Route id to the era it opens. Names follow the spec's RTE-001 text. */
    private static final Map<String, Integer> ROUTES = Map.ofEntries(
            Map.entry("era1_create_processing", 2), Map.entry("era1_magic_processing", 2), Map.entry("era1_colony_processing", 2),
            Map.entry("era2_machine_grid", 3), Map.entry("era2_magic_generators", 3), Map.entry("era2_colony_power_plant", 3),
            Map.entry("era3_conquest", 4), Map.entry("era3_colony_expedition", 4), Map.entry("era3_survey_chain", 4),
            Map.entry("era4_boss_victory", 5), Map.entry("era4_assisted_victory", 5),
            Map.entry("era5_boss_victory", 6), Map.entry("era5_assisted_victory", 6),
            Map.entry("era6_tokamak_player", 7), Map.entry("era6_tokamak_colony", 7),
            Map.entry("era7_player_run", 8), Map.entry("era7_colony_service", 8));

    public record Outcome(boolean accepted, int era, String reason) {}

    private EraGates() {}

    public static Optional<Integer> opens(String route) {
        return Optional.ofNullable(ROUTES.get(route));
    }

    public static java.util.Set<String> routes() {
        return ROUTES.keySet();
    }

    /** Result of completing {@code route} in a world currently at {@code currentEra}. */
    public static Outcome complete(int currentEra, String route) {
        Integer opens = ROUTES.get(route);
        if (opens == null) {
            return new Outcome(false, currentEra, "unknown route");
        }
        int current = EraRules.clamp(currentEra);
        if (current >= opens) {
            return new Outcome(false, current, "era already reached");
        }
        if (current < opens - 1) {
            return new Outcome(false, current, "the previous era's gate is not passed");
        }
        return new Outcome(true, opens, "advanced");
    }

    /** Routes that open the given era, for the two-routes check (RTE-001). */
    public static long routesOpening(int era) {
        return ROUTES.values().stream().filter(e -> e == era).count();
    }
}
