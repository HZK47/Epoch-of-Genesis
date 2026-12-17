package org.epochsofgenesis.item;

import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.effect.MobEffectInstance;
import net.minecraft.world.effect.MobEffects;
import org.epochsofgenesis.combat.UtilityGadget;

/**
 * Pressure Seal (GAD-006): water breathing while on, 1k FE and 1 Heat per second. The doc's pressure protection
 * and "hull breach under heavy hits" counter are not built (no pressure hazard exists yet).
 */
public final class PressureSealItem extends ToggleGadgetItem {
    public PressureSealItem(Properties properties) {
        super(properties, UtilityGadget.PRESSURE_SEAL);
    }

    @Override
    public void apply(ServerPlayer user) {
        user.addEffect(new MobEffectInstance(MobEffects.WATER_BREATHING, 60, 0, true, false, true));
    }

    @Override
    public void remove(ServerPlayer user) {
        var effect = user.getEffect(MobEffects.WATER_BREATHING);
        if (effect != null && effect.isAmbient() && effect.getDuration() <= 60) {
            user.removeEffect(MobEffects.WATER_BREATHING);
        }
    }
}
