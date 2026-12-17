package org.epochsofgenesis.entity;

import net.minecraft.client.model.HumanoidModel;
import net.minecraft.client.model.geom.ModelLayers;
import net.minecraft.client.renderer.entity.HumanoidMobRenderer;
import net.minecraft.resources.ResourceLocation;
import net.neoforged.api.distmarker.Dist;
import net.neoforged.bus.api.SubscribeEvent;
import net.neoforged.fml.common.EventBusSubscriber;
import net.neoforged.neoforge.client.event.EntityRenderersEvent;
import org.epochsofgenesis.bootstrap.CdgCore;

/** Client-only renderer registration: the body is drawn as a default-skin humanoid. */
@EventBusSubscriber(modid = CdgCore.MOD_ID, value = Dist.CLIENT)
public final class CombatLogClient {
    private static final ResourceLocation SKIN =
            ResourceLocation.withDefaultNamespace("textures/entity/player/wide/steve.png");

    private CombatLogClient() {}

    @SubscribeEvent
    public static void registerRenderers(EntityRenderersEvent.RegisterRenderers event) {
        event.registerEntityRenderer(CombatLogEntities.COMBAT_LOG_BODY.get(), ctx ->
                new HumanoidMobRenderer<CombatLogBody, HumanoidModel<CombatLogBody>>(
                        ctx, new HumanoidModel<>(ctx.bakeLayer(ModelLayers.PLAYER)), 0.5F) {
                    @Override
                    public ResourceLocation getTextureLocation(CombatLogBody entity) {
                        return SKIN;
                    }
                });
    }
}
