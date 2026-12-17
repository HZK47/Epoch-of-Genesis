package org.epochsofgenesis.item;

import net.minecraft.server.level.ServerPlayer;
import org.epochsofgenesis.combat.UtilityGadget;

/** Echo Damper (GAD-006): toggle; footsteps and actions make no vibrations. The effect lives in {@code EchoDamperEvents}. */
public final class EchoDamperItem extends ToggleGadgetItem {
    public EchoDamperItem(Properties properties) {
        super(properties, UtilityGadget.ECHO_DAMPER);
    }

    @Override
    public void apply(ServerPlayer user) {}

    @Override
    public void remove(ServerPlayer user) {}
}
