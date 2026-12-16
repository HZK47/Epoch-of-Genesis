package org.epochsofgenesis.combat;

/**
 * PvP opt-in rule (PVP-001), pure logic. A player-versus-player hit lands only when both players
 * have PvP on, with these overrides in priority order: teammates never hurt each other; an arena
 * switches PvP on for everyone inside; claimed land is safe. Team, claim and arena facts come from
 * integrations (FTB Teams, FTB Chunks, Arena Core) that are supplied by the caller.
 */
public final class PvpPolicy {
    private PvpPolicy() {}

    public record Context(boolean attackerOptedIn, boolean victimOptedIn, boolean sameTeam,
                          boolean inSafeClaim, boolean inArena) {
        /** Context with no team, claim or arena facts: only the two flags matter. */
        public static Context flagsOnly(boolean attackerOptedIn, boolean victimOptedIn) {
            return new Context(attackerOptedIn, victimOptedIn, false, false, false);
        }
    }

    public static boolean hitLands(Context context) {
        if (context.sameTeam()) {
            return false;
        }
        if (context.inArena()) {
            return true;
        }
        if (context.inSafeClaim()) {
            return false;
        }
        return context.attackerOptedIn() && context.victimOptedIn();
    }
}
