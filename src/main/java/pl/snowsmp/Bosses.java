package pl.snowsmp;

import com.google.gson.JsonArray;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import com.mojang.brigadier.arguments.StringArgumentType;
import java.io.Reader;
import java.nio.file.Files;
import java.nio.file.Path;
import net.minecraft.commands.CommandSourceStack;
import net.minecraft.commands.Commands;
import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.entity.Mob;
import net.minecraft.world.level.storage.LevelResource;
import net.neoforged.bus.api.SubscribeEvent;
import net.neoforged.neoforge.event.RegisterCommandsEvent;

/** Komenda /snowboss: przyzywa bossa na jego arenie (pozycje z world/snowsmp_lochy.json). */
public class Bosses {
    @SubscribeEvent
    public void onCommands(RegisterCommandsEvent event) {
        event.getDispatcher().register(Commands.literal("snowboss")
                .requires(s -> s.hasPermission(2))
                .then(Commands.literal("lista").executes(c -> list(c.getSource())))
                .then(Commands.literal("spawn")
                        .then(Commands.argument("boss", StringArgumentType.word())
                                .suggests((c, b) -> {
                                    for (String n : new String[]{"balwan", "yeti", "krampus", "wiedzma", "piernik", "kraken", "palac"}) b.suggest(n);
                                    return b.buildFuture();
                                })
                                .executes(c -> spawn(c.getSource(), StringArgumentType.getString(c, "boss"))))));
    }

    private static JsonObject arenas(CommandSourceStack src) throws Exception {
        Path file = src.getServer().getWorldPath(LevelResource.ROOT).resolve("snowsmp_lochy.json");
        try (Reader r = Files.newBufferedReader(file)) {
            return JsonParser.parseReader(r).getAsJsonObject();
        }
    }

    private static int list(CommandSourceStack src) {
        try {
            JsonObject all = arenas(src);
            for (String key : all.keySet()) {
                JsonArray p = all.getAsJsonArray(key);
                src.sendSuccess(() -> Component.literal(key + ": " + p.get(0) + " " + p.get(2) + " " + p.get(1)), false);
            }
            return 1;
        } catch (Exception e) {
            src.sendFailure(Component.literal("Brak pliku snowsmp_lochy.json w swiecie: " + e.getMessage()));
            return 0;
        }
    }

    public static Mob create(String boss, ServerLevel level) {
        return switch (boss) {
            case "balwan" -> SnowSmp.REBEL_SNOWMAN.get().create(level);
            case "yeti" -> SnowSmp.YETI.get().create(level);
            case "krampus" -> SnowSmp.KRAMPUS.get().create(level);
            case "wiedzma" -> SnowSmp.ICE_WITCH.get().create(level);
            case "piernik" -> SnowSmp.GINGER_KING.get().create(level);
            case "kraken" -> SnowSmp.KRAKEN.get().create(level);
            case "palac" -> SnowSmp.NUTCRACKER.get().create(level);
            default -> null;
        };
    }

    private static int spawn(CommandSourceStack src, String boss) {
        ServerLevel level = src.getServer().overworld();
        Mob mob = create(boss, level);
        if (mob == null) {
            src.sendFailure(Component.literal("Boss '" + boss + "' jeszcze nie jest gotowy."));
            return 0;
        }
        try {
            JsonArray p = arenas(src).getAsJsonArray(boss);
            double x = p.get(0).getAsDouble() + 0.5, z = p.get(1).getAsDouble() + 0.5, y = p.get(2).getAsDouble() + 3;
            level.getChunk((int) Math.floor(x) >> 4, (int) Math.floor(z) >> 4);
            mob.moveTo(x, y, z, 0f, 0f);
            level.addFreshEntity(mob);
            src.sendSuccess(() -> Component.literal("Przyzwano bossa: " + boss), true);
            return 1;
        } catch (Exception e) {
            src.sendFailure(Component.literal("Nie znaleziono areny '" + boss + "': " + e.getMessage()));
            return 0;
        }
    }
}