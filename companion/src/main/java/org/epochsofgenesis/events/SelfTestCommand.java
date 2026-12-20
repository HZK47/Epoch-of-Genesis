package org.epochsofgenesis.events;

import com.mojang.authlib.GameProfile;
import java.lang.reflect.Method;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import java.util.function.Consumer;
import net.minecraft.commands.Commands;
import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.item.ItemStack;
import net.neoforged.bus.api.SubscribeEvent;
import net.neoforged.fml.common.EventBusSubscriber;
import net.neoforged.neoforge.common.util.FakePlayerFactory;
import net.neoforged.neoforge.event.RegisterCommandsEvent;
import org.epochsofgenesis.bootstrap.CdgCore;

/**
 * {@code /cdg selftest} (permission level 4): administrator diagnostic that drives a NeoForge fake player through
 * integrations that otherwise need a real client: the Project MMO Smithing read and the claim of a gold-coin
 * FTB Quests reward. Mod classes are reached by reflection so the command works with or without those mods.
 */
@EventBusSubscriber(modid = CdgCore.MOD_ID)
public final class SelfTestCommand {
    private static final String COIN = "lightmanscurrency:coin_gold";

    private SelfTestCommand() {}

    @SubscribeEvent
    public static void register(RegisterCommandsEvent event) {
        event.getDispatcher().register(Commands.literal("cdg")
                .then(Commands.literal("selftest").requires(source -> source.hasPermission(4)).executes(ctx -> {
                    var level = ctx.getSource().getLevel();
                    ServerPlayer fake = FakePlayerFactory.get(level, new GameProfile(UUID.nameUUIDFromBytes(
                            "cdg-selftest".getBytes(java.nio.charset.StandardCharsets.UTF_8)), "cdg_selftest"));
                    for (String line : run(fake)) {
                        ctx.getSource().sendSuccess(() -> Component.literal(line), false);
                    }
                    return 1;
                })));
    }

    static List<String> run(ServerPlayer player) {
        List<String> out = new ArrayList<>();
        out.add("selftest smithingLevel(fake player) = " + GradeEvents.smithingLevel(player));
        List<String> whistles = new ArrayList<>();
        for (var id : net.minecraft.core.registries.BuiltInRegistries.ITEM.keySet()) {
            if (WhistleGate.isWhistle(id.getNamespace(), id.getPath())) {
                whistles.add(id + "=" + WhistleGateEvents.denies(player, id));
            }
        }
        out.add("selftest whistle items (era " + org.epochsofgenesis.progression.EraData.get(player.server).era()
                + ") " + whistles.size() + ": " + (whistles.size() > 6 ? whistles.subList(0, 6) : whistles));
        try {
            Class.forName("harmonised.pmmo.api.APIUtils").getMethod("setLevel", String.class,
                    net.minecraft.world.entity.player.Player.class, int.class).invoke(null, "smithing", player, 37);
            out.add("selftest smithingLevel after setLevel(37) = " + GradeEvents.smithingLevel(player));
        } catch (ReflectiveOperationException | RuntimeException | LinkageError e) {
            out.add("selftest Project MMO setLevel failed: " + e);
        }
        try {
            Class<?> fileClass = Class.forName("dev.ftb.mods.ftbquests.quest.ServerQuestFile");
            Object file = fileClass.getField("INSTANCE").get(null);
            Class<?> questClass = Class.forName("dev.ftb.mods.ftbquests.quest.Quest");
            Class<?> itemReward = Class.forName("dev.ftb.mods.ftbquests.quest.reward.ItemReward");
            Method claim = Class.forName("dev.ftb.mods.ftbquests.quest.reward.Reward")
                    .getMethod("claim", ServerPlayer.class, boolean.class);
            Method rewards = questClass.getMethod("getRewards");
            Object[] target = new Object[1];
            Consumer<Object> scan = quest -> {
                try {
                    for (Object reward : (java.util.Collection<?>) rewards.invoke(quest)) {
                        if (target[0] == null && itemReward.isInstance(reward)
                                && ((ItemStack) itemReward.getMethod("getItem").invoke(reward)).getItem().toString()
                                        .contains("coin_gold")) {
                            target[0] = reward;
                        }
                    }
                } catch (ReflectiveOperationException e) {
                    out.add("selftest quest scan failed: " + e);
                }
            };
            fileClass.getMethod("forAllQuests", Consumer.class).invoke(file, scan);
            if (target[0] == null) {
                out.add("selftest no gold-coin reward found");
            } else {
                int before = countCoins(player);
                Object claimed = claim.invoke(target[0], player, false);
                out.add("selftest claim returned " + claimed + "; coins in inventory " + before + " -> " + countCoins(player));
            }
        } catch (ReflectiveOperationException | RuntimeException | LinkageError e) {
            out.add("selftest FTB Quests part failed: " + e);
        }
        return out;
    }

    private static int countCoins(ServerPlayer player) {
        int n = 0;
        for (ItemStack stack : player.getInventory().items) {
            if (net.minecraft.core.registries.BuiltInRegistries.ITEM.getKey(stack.getItem()).toString().equals(COIN)) {
                n += stack.getCount();
            }
        }
        return n;
    }
}
