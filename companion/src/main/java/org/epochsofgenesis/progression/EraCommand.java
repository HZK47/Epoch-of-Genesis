package org.epochsofgenesis.progression;

import com.mojang.brigadier.arguments.IntegerArgumentType;
import net.minecraft.commands.Commands;
import net.minecraft.network.chat.Component;
import net.neoforged.bus.api.SubscribeEvent;
import net.neoforged.fml.common.EventBusSubscriber;
import net.neoforged.neoforge.event.RegisterCommandsEvent;
import org.epochsofgenesis.bootstrap.CdgCore;

/** {@code /cdg era get} and {@code /cdg era set <1-8>}: administrator control of the world era (permission level 2). */
@EventBusSubscriber(modid = CdgCore.MOD_ID)
public final class EraCommand {
    private EraCommand() {}

    @SubscribeEvent
    public static void register(RegisterCommandsEvent event) {
        event.getDispatcher().register(Commands.literal("cdg")
                .requires(source -> source.hasPermission(2))
                .then(Commands.literal("era")
                        .then(Commands.literal("get").executes(ctx -> {
                            int era = EraData.get(ctx.getSource().getServer()).era();
                            ctx.getSource().sendSuccess(() -> Component.translatable("cdg.era.current", era), false);
                            return era;
                        }))
                        .then(Commands.literal("route").then(Commands.argument("route",
                                com.mojang.brigadier.arguments.StringArgumentType.word())
                                .suggests((ctx, builder) -> net.minecraft.commands.SharedSuggestionProvider.suggest(
                                        EraGates.routes(), builder))
                                .executes(ctx -> {
                            String route = com.mojang.brigadier.arguments.StringArgumentType.getString(ctx, "route");
                            EraData data = EraData.get(ctx.getSource().getServer());
                            EraGates.Outcome outcome = EraGates.complete(data.era(), route);
                            if (outcome.accepted()) {
                                data.advanceTo(outcome.era());
                                ctx.getSource().sendSuccess(() -> Component.translatable("cdg.era.set", outcome.era()), true);
                                return outcome.era();
                            }
                            ctx.getSource().sendFailure(Component.translatable("cdg.era.route_refused", outcome.reason()));
                            return 0;
                        })))
                        .then(Commands.literal("set").then(Commands.argument("era",
                                IntegerArgumentType.integer(EraRules.FIRST, EraRules.LAST)).executes(ctx -> {
                            int era = IntegerArgumentType.getInteger(ctx, "era");
                            EraData.get(ctx.getSource().getServer()).set(era);
                            ctx.getSource().sendSuccess(() -> Component.translatable("cdg.era.set", era), true);
                            return era;
                        })))));
    }
}
