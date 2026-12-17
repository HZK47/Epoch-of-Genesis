package org.epochsofgenesis.entity;

import net.minecraft.core.registries.Registries;
import net.minecraft.world.entity.EntityType;
import net.minecraft.world.entity.MobCategory;
import net.neoforged.bus.api.IEventBus;
import net.neoforged.neoforge.event.entity.EntityAttributeCreationEvent;
import net.neoforged.neoforge.registries.DeferredHolder;
import net.neoforged.neoforge.registries.DeferredRegister;
import org.epochsofgenesis.bootstrap.CdgCore;

/** Registers the combat-log body entity (PVP-002). */
public final class CombatLogEntities {
    private static final DeferredRegister<EntityType<?>> ENTITIES =
            DeferredRegister.create(Registries.ENTITY_TYPE, CdgCore.MOD_ID);

    public static final DeferredHolder<EntityType<?>, EntityType<CombatLogBody>> COMBAT_LOG_BODY =
            ENTITIES.register("combat_log_body", () -> EntityType.Builder
                    .of(CombatLogBody::new, MobCategory.MISC)
                    .sized(0.6F, 1.8F)
                    .clientTrackingRange(8)
                    .noSummon()
                    .build("combat_log_body"));

    private CombatLogEntities() {}

    public static void register(IEventBus modBus) {
        ENTITIES.register(modBus);
        modBus.addListener((EntityAttributeCreationEvent e) ->
                e.put(COMBAT_LOG_BODY.get(), CombatLogBody.attributes().build()));
    }
}
