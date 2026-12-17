package org.epochsofgenesis.item;

import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.entity.ai.attributes.AttributeInstance;
import net.minecraft.world.entity.ai.attributes.AttributeModifier;
import net.minecraft.world.entity.ai.attributes.Attributes;
import org.epochsofgenesis.bootstrap.CdgCore;
import org.epochsofgenesis.combat.UtilityGadget;

/** Grav Anchor (GAD-006): immune to knockback while on, but you cannot jump or glide. 2k FE and 3 Heat per second. */
public final class GravAnchorItem extends ToggleGadgetItem {
    static final ResourceLocation KNOCKBACK_ID = ResourceLocation.fromNamespaceAndPath(CdgCore.MOD_ID, "grav_anchor_knockback");
    static final ResourceLocation JUMP_ID = ResourceLocation.fromNamespaceAndPath(CdgCore.MOD_ID, "grav_anchor_jump");

    public GravAnchorItem(Properties properties) {
        super(properties, UtilityGadget.GRAV_ANCHOR);
    }

    @Override
    public void apply(ServerPlayer user) {
        ensure(user.getAttribute(Attributes.KNOCKBACK_RESISTANCE), new AttributeModifier(KNOCKBACK_ID, 1.0D, AttributeModifier.Operation.ADD_VALUE));
        ensure(user.getAttribute(Attributes.JUMP_STRENGTH), new AttributeModifier(JUMP_ID, -1.0D, AttributeModifier.Operation.ADD_MULTIPLIED_TOTAL));
        if (user.isFallFlying()) {
            user.stopFallFlying();
        }
    }

    @Override
    public void tickSecond(ServerPlayer user) {
        if (user.isFallFlying()) {
            user.stopFallFlying();
        }
    }

    @Override
    public void remove(ServerPlayer user) {
        var knock = user.getAttribute(Attributes.KNOCKBACK_RESISTANCE);
        var jump = user.getAttribute(Attributes.JUMP_STRENGTH);
        if (knock != null) {
            knock.removeModifier(KNOCKBACK_ID);
        }
        if (jump != null) {
            jump.removeModifier(JUMP_ID);
        }
    }

    private static void ensure(AttributeInstance attribute, AttributeModifier modifier) {
        if (attribute != null && !attribute.hasModifier(modifier.id())) {
            attribute.addTransientModifier(modifier);
        }
    }
}
