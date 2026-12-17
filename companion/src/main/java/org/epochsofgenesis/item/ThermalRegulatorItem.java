package org.epochsofgenesis.item;

import net.minecraft.server.level.ServerPlayer;
import org.epochsofgenesis.combat.UtilityGadget;

/** Thermal Regulator (GAD-006): toggle; counters the Heat hazard meter while on. 1k FE and 1 Heat per second. */
public final class ThermalRegulatorItem extends ToggleGadgetItem {
    public ThermalRegulatorItem(Properties properties) {
        super(properties, UtilityGadget.THERMAL_REGULATOR);
    }

    @Override
    public void apply(ServerPlayer user) {}

    @Override
    public void remove(ServerPlayer user) {}
}
