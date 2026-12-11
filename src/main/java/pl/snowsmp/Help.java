package pl.snowsmp;

import com.google.gson.JsonArray;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import com.mojang.brigadier.CommandDispatcher;
import com.mojang.brigadier.arguments.StringArgumentType;
import java.io.Reader;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.ZonedDateTime;
import java.time.temporal.ChronoUnit;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import net.minecraft.ChatFormatting;
import net.minecraft.commands.CommandSourceStack;
import net.minecraft.commands.Commands;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.network.chat.ClickEvent;
import net.minecraft.network.chat.Component;
import net.minecraft.network.chat.HoverEvent;
import net.minecraft.network.chat.MutableComponent;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.Mob;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.storage.LevelResource;
import net.minecraft.world.phys.AABB;
import net.neoforged.bus.api.SubscribeEvent;
import net.neoforged.neoforge.event.RegisterCommandsEvent;
import net.neoforged.neoforge.event.entity.living.LivingDeathEvent;
import net.neoforged.neoforge.event.entity.player.PlayerEvent;
import net.neoforged.neoforge.event.tick.ServerTickEvent;
import pl.snowsmp.boss.Loot;
import pl.snowsmp.boss.RebelSnowman;
import pl.snowsmp.boss.SnowBoss;

/** /help, /help admin, /bossy, /wydarzenia + ogloszenia na czacie (powitanie, gotowy oltarz, pokonany boss). */
public class Help {
    private static final ZoneId ZONE = ZoneId.of("Europe/Warsaw");

    /** klucz areny -> nazwa bossa i id encji (do lupow). */
    public static final Map<String, String[]> BOSSES = new LinkedHashMap<>();

    static {
        BOSSES.put("balwan", new String[]{"Zbuntowany Bałwan", "zbuntowany_balwan", "Śnieżna Forteca"});
        BOSSES.put("yeti", new String[]{"Yeti", "yeti", "Jaskinia Yeti"});
        BOSSES.put("wiedzma", new String[]{"Lodowa Wiedźma", "lodowa_wiedzma", "Wieża Lodowej Wiedźmy"});
        BOSSES.put("krampus", new String[]{"Krampus", "krampus", "Krypta Krampusa"});
        BOSSES.put("piernik", new String[]{"Piernikowy Król", "piernikowy_krol", "Piernikowy Zamek"});
        BOSSES.put("kraken", new String[]{"Kraken", "kraken", "Kopuła Krakena"});
        BOSSES.put("palac", new String[]{"Dziadek do Orzechów", "dziadek_do_orzechow", "Pałac"});
    }

    // ------------------------------------------------------------------ pomocnicze
    private static MutableComponent title(String t) {
        return Component.literal("❄ " + t + " ❄").withStyle(ChatFormatting.AQUA, ChatFormatting.BOLD);
    }

    private static MutableComponent cmd(String command, String desc) {
        String typed = command.contains("<") ? command.substring(0, command.indexOf('<')) : command;
        return Component.literal(" " + command).withStyle(st -> st.withColor(ChatFormatting.GOLD)
                        .withClickEvent(new ClickEvent(ClickEvent.Action.SUGGEST_COMMAND, typed.split(" \\|")[0].trim()))
                        .withHoverEvent(new HoverEvent(HoverEvent.Action.SHOW_TEXT, Component.literal("Kliknij, żeby wpisać"))))
                .append(Component.literal(" - " + desc).withStyle(ChatFormatting.GRAY));
    }

    private static MutableComponent info(String icon, String head, String text) {
        return Component.literal(" " + icon + " ").withStyle(ChatFormatting.WHITE)
                .append(Component.literal(head + ": ").withStyle(ChatFormatting.YELLOW))
                .append(Component.literal(text).withStyle(ChatFormatting.GRAY));
    }

    private static void send(CommandSourceStack src, List<Component> lines) {
        for (Component c : lines) {
            src.sendSuccess(() -> c, false);
        }
    }

    static JsonObject arenas(MinecraftServer server) {
        Path file = server.getWorldPath(LevelResource.ROOT).resolve("snowsmp_lochy.json");
        try (Reader r = Files.newBufferedReader(file)) {
            return JsonParser.parseReader(r).getAsJsonObject();
        } catch (Exception e) {
            return new JsonObject();
        }
    }

    // ------------------------------------------------------------------ komendy
    @SubscribeEvent
    public void onCommands(RegisterCommandsEvent event) {
        CommandDispatcher<CommandSourceStack> d = event.getDispatcher();
        d.register(Commands.literal("help").executes(c -> help(c.getSource()))
                .then(Commands.literal("admin").requires(s -> s.hasPermission(2)).executes(c -> admin(c.getSource()))));
        d.register(Commands.literal("pomoc").executes(c -> help(c.getSource()))
                .then(Commands.literal("admin").requires(s -> s.hasPermission(2)).executes(c -> admin(c.getSource()))));
        d.register(Commands.literal("bossy").executes(c -> bosses(c.getSource())));
        d.register(Commands.literal("wydarzenia").executes(c -> events(c.getSource())));
        d.register(Commands.literal("snowaltar").requires(s -> s.hasPermission(2))
                .then(Commands.literal("reset").executes(c -> resetAltars(c.getSource(), null))
                        .then(Commands.argument("boss", StringArgumentType.word())
                                .suggests((c, b) -> {
                                    BOSSES.keySet().forEach(b::suggest);
                                    return b.buildFuture();
                                })
                                .executes(c -> resetAltars(c.getSource(), StringArgumentType.getString(c, "boss"))))));
        d.register(Commands.literal("snowloot").requires(s -> s.hasPermission(2))
                .then(Commands.argument("boss", StringArgumentType.word())
                        .suggests((c, b) -> {
                            BOSSES.keySet().forEach(b::suggest);
                            return b.buildFuture();
                        })
                        .executes(c -> {
                            String[] b = BOSSES.get(StringArgumentType.getString(c, "boss"));
                            ServerPlayer p = c.getSource().getPlayerOrException();
                            if (b == null) {
                                c.getSource().sendFailure(Component.literal("Nie ma takiego bossa."));
                                return 0;
                            }
                            for (ItemStack s : Loot.forBoss(b[1])) {
                                if (!p.getInventory().add(s)) {
                                    p.drop(s, false);
                                }
                            }
                            c.getSource().sendSuccess(() -> Component.literal("Dano łupy: " + b[0]), true);
                            return 1;
                        })));
    }

    private int help(CommandSourceStack src) {
        List<Component> l = new ArrayList<>();
        l.add(title("SnowSMP - pomoc"));
        l.add(Component.literal("Komendy (kliknij, żeby wpisać):").withStyle(ChatFormatting.WHITE));
        l.add(cmd("/help", "ta pomoc"));
        l.add(cmd("/bossy", "bossowie, gdzie są i czy ołtarz jest gotowy"));
        l.add(cmd("/metro", "gdzie jest pociąg, stacje metra"));
        l.add(cmd("/wydarzenia", "najbliższe PvP, Wigilia, gotowe ołtarze"));
        l.add(Component.literal("Jak to działa:").withStyle(ChatFormatting.WHITE));
        l.add(info("⚔", "Bossowie", "w lochu kliknij prawym ołtarz (lodestone z lampionem). Każdy boss ma swoją broń 3D, Yeti też Buty Yeti na szybkość. Ołtarz odpoczywa 20 min."));
        l.add(info("☠", "Śmierć", "przepada ok. 15% stacków (narzędzia i zbroja nigdy), reszta czeka w grobie (lodestone). Współrzędne grobu dostajesz na czacie, grób nie znika, otwierasz go PPM."));
        l.add(info("🔑", "Konto", "pierwsze wejście: /register hasło hasło, potem /login hasło. Zmiana hasła: /changepass."));
        l.add(info("🛡", "Lochy", "możesz w nich kopać, ale po 5 min wszystko samo wraca. Postawione tam bloki znikną."));
        l.add(info("🗡", "PvP", "tylko na arenie (-170, 200) albo w czasie eventu: piątek i sobota 20:00-21:00."));
        l.add(info("🚇", "Metro", "4 stacje: Szczyt, Jezioro, Jarmark, Las. Wejścia to pawilony z literą M."));
        l.add(info("🎙", "Głos", "czat głosowy z bliska (Simple Voice Chat, klawisz V)."));
        if (src.hasPermission(2)) {
            l.add(cmd("/help admin", "komendy dla admina"));
        }
        send(src, l);
        return 1;
    }

    private int admin(CommandSourceStack src) {
        List<Component> l = new ArrayList<>();
        l.add(title("SnowSMP - admin"));
        l.add(cmd("/snowboss lista", "areny bossów z koordynatami"));
        l.add(cmd("/snowboss spawn <boss>", "przyzwij bossa na jego arenie"));
        l.add(cmd("/snowaltar reset [boss]", "wyzeruj odnowienie ołtarzy"));
        l.add(cmd("/snowloot <boss>", "daj sobie łupy bossa (test)"));
        l.add(cmd("/snowmetro stan", "pociągi: gdzie są, dokąd jadą"));
        l.add(cmd("/snowmetro buduj", "dołóż brakujące tory, stacje i pociągi"));
        l.add(cmd("/snowmetro reset", "awaria: usuń pociągi, napraw tory, złóż składy od nowa"));
        l.add(cmd("/snowpvp on | off | auto", "PvP na stałe / wyłączone / wg godzin"));
        l.add(cmd("/snowstrefa lista", "strefy chronione i ile bloków czeka na naprawę"));
        l.add(cmd("/snowstrefa napraw", "napraw wszystkie lochy od razu"));
        l.add(cmd("/snowstrefa pauza", "wyłącz ochronę na czas przebudowy (kreatywny i tak omija)"));
        l.add(cmd("/neoforge tps", "wydajność serwera (20 TPS = idealnie)"));
        l.add(Component.literal(" Tryb kreatywny omija ochronę stref.").withStyle(ChatFormatting.DARK_GRAY));
        send(src, l);
        return 1;
    }

    private static boolean alive(ServerLevel level, int x, int y, int z) {
        if (!level.isLoaded(new net.minecraft.core.BlockPos(x, y, z))) {
            return false;
        }
        AABB area = new AABB(x - 80, y - 40, z - 80, x + 80, y + 60, z + 80);
        return !level.getEntitiesOfClass(Mob.class, area, m -> m.isAlive() && (m instanceof SnowBoss || m instanceof RebelSnowman)).isEmpty();
    }

    private int bosses(CommandSourceStack src) {
        ServerLevel level = src.getServer().overworld();
        JsonObject all = arenas(src.getServer());
        Altars.Data data = Altars.Data.get(level);
        long now = level.getGameTime();
        List<Component> l = new ArrayList<>();
        l.add(title("Bossowie"));
        for (var e : BOSSES.entrySet()) {
            JsonArray p = all.getAsJsonArray(e.getKey());
            if (p == null) {
                continue;
            }
            int x = p.get(0).getAsInt(), z = p.get(1).getAsInt(), y = p.get(2).getAsInt();
            long next = data.next.getOrDefault(e.getKey(), 0L);
            MutableComponent state;
            if (alive(level, x, y, z)) {
                state = Component.literal("WALKA TRWA").withStyle(ChatFormatting.RED, ChatFormatting.BOLD);
            } else if (now < next) {
                state = Component.literal("ołtarz odpoczywa " + ((next - now) / 1200 + 1) + " min").withStyle(ChatFormatting.GRAY);
            } else {
                state = Component.literal("gotowy").withStyle(ChatFormatting.GREEN);
            }
            List<ItemStack> loot = Loot.forBoss(e.getValue()[1]);
            MutableComponent hover = Component.literal("Łupy:").withStyle(ChatFormatting.GOLD);
            for (ItemStack s : loot) {
                hover.append(Component.literal("\n- ").append(s.getHoverName()));
            }
            l.add(Component.literal(" " + e.getValue()[0]).withStyle(st -> st.withColor(ChatFormatting.AQUA)
                            .withHoverEvent(new HoverEvent(HoverEvent.Action.SHOW_TEXT, hover)))
                    .append(Component.literal(" (" + e.getValue()[2] + ", " + x + " " + z + "): ").withStyle(ChatFormatting.DARK_GRAY))
                    .append(state));
        }
        l.add(Component.literal(" Najedź na nazwę bossa, żeby zobaczyć łupy.").withStyle(ChatFormatting.DARK_GRAY));
        send(src, l);
        return 1;
    }

    static ZonedDateTime nextPvp() {
        ZonedDateTime t = ZonedDateTime.now(ZONE).truncatedTo(ChronoUnit.HOURS);
        for (int i = 0; i < 24 * 8; i++) {
            if (Pvp.scheduled(t)) {
                return t;
            }
            t = t.plusHours(1);
        }
        return null;
    }

    private int events(CommandSourceStack src) {
        List<Component> l = new ArrayList<>();
        l.add(title("Wydarzenia"));
        if (SnowSmp.PVP != null && SnowSmp.PVP.active()) {
            l.add(info("🗡", "PvP", "TRWA teraz!"));
        } else {
            ZonedDateTime n = nextPvp();
            if (n != null) {
                String day = switch (n.getDayOfWeek()) {
                    case FRIDAY -> "piątek";
                    case SATURDAY -> "sobota";
                    default -> n.getDayOfWeek().toString().toLowerCase();
                };
                long h = ChronoUnit.MINUTES.between(ZonedDateTime.now(ZONE), n);
                l.add(info("🗡", "Następne PvP", day + " " + n.toLocalDate() + " o 20:00 (za " + (h / 60) + " h " + (h % 60) + " min)"));
            }
        }
        LocalDate today = LocalDate.now(ZONE);
        LocalDate eve = LocalDate.of(today.getYear(), 12, 24);
        long days = ChronoUnit.DAYS.between(today, eve);
        l.add(info("🎄", "Wigilia", days > 0 ? "za " + days + " dni" : days == 0 ? "DZISIAJ! Wesołych Świąt!" : "już była - Wesołych Świąt!"));
        ServerLevel level = src.getServer().overworld();
        Altars.Data data = Altars.Data.get(level);
        long now = level.getGameTime();
        List<String> ready = new ArrayList<>();
        List<String> waiting = new ArrayList<>();
        JsonObject all = arenas(src.getServer());
        for (var e : BOSSES.entrySet()) {
            if (!all.has(e.getKey())) {
                continue;
            }
            long next = data.next.getOrDefault(e.getKey(), 0L);
            if (now >= next) {
                ready.add(e.getValue()[0]);
            } else {
                waiting.add(e.getValue()[0] + " za " + ((next - now) / 1200 + 1) + " min");
            }
        }
        l.add(info("⚔", "Ołtarze gotowe", ready.isEmpty() ? "żaden" : String.join(", ", ready)));
        if (!waiting.isEmpty()) {
            l.add(info("⏳", "Odpoczywają", String.join(", ", waiting)));
        }
        l.add(cmd("/metro", "kiedy pociąg"));
        send(src, l);
        return 1;
    }

    private int resetAltars(CommandSourceStack src, String boss) {
        Altars.Data data = Altars.Data.get(src.getServer().overworld());
        if (boss == null) {
            data.next.clear();
        } else {
            data.next.remove(boss);
        }
        data.setDirty();
        src.sendSuccess(() -> Component.literal("Ołtarze gotowe: " + (boss == null ? "wszystkie" : boss)), true);
        return 1;
    }

    // ------------------------------------------------------------------ ogloszenia
    @SubscribeEvent
    public void onJoin(PlayerEvent.PlayerLoggedInEvent event) {
        if (event.getEntity() instanceof ServerPlayer p) {
            p.sendSystemMessage(Component.literal("❄ Witaj na SnowSMP, " + p.getName().getString() + "! ").withStyle(ChatFormatting.AQUA)
                    .append(Component.literal("Wpisz ").withStyle(ChatFormatting.GRAY))
                    .append(Component.literal("/help").withStyle(st -> st.withColor(ChatFormatting.GOLD)
                            .withClickEvent(new ClickEvent(ClickEvent.Action.RUN_COMMAND, "/help"))))
                    .append(Component.literal(", żeby zobaczyć komendy i zasady.").withStyle(ChatFormatting.GRAY)));
        }
    }

    @SubscribeEvent
    public void onDeath(LivingDeathEvent event) {
        if (!(event.getEntity() instanceof SnowBoss || event.getEntity() instanceof RebelSnowman)
                || !(event.getEntity().level() instanceof ServerLevel level)) {
            return;
        }
        Entity killer = event.getSource().getEntity();
        String id = BuiltInRegistries.ENTITY_TYPE.getKey(event.getEntity().getType()).getPath();
        MutableComponent msg = Component.literal("⚔ ").withStyle(ChatFormatting.GOLD)
                .append(event.getEntity().getDisplayName().copy().withStyle(ChatFormatting.GOLD, ChatFormatting.BOLD))
                .append(Component.literal(" pokonany" + (killer != null ? " przez " + killer.getName().getString() : "") + "! Łup: ").withStyle(ChatFormatting.YELLOW));
        boolean first = true;
        for (ItemStack s : Loot.forBoss(id)) {
            if (!first) {
                msg.append(Component.literal(", ").withStyle(ChatFormatting.YELLOW));
            }
            msg.append(s.getHoverName().copy().withStyle(ChatFormatting.LIGHT_PURPLE));
            first = false;
        }
        level.getServer().getPlayerList().broadcastSystemMessage(msg, false);
    }

    @SubscribeEvent
    public void onTick(ServerTickEvent.Post event) {
        MinecraftServer server = event.getServer();
        if (server.getTickCount() % 100 != 0) {
            return;
        }
        ServerLevel level = server.overworld();
        Altars.Data data = Altars.Data.get(level);
        long now = level.getGameTime();
        List<String> done = new ArrayList<>();
        for (var e : data.next.entrySet()) {
            if (now >= e.getValue()) {
                done.add(e.getKey());
            }
        }
        if (done.isEmpty()) {
            return;
        }
        JsonObject all = arenas(server);
        for (String key : done) {
            data.next.remove(key);
            String[] b = BOSSES.get(key);
            JsonArray p = all.getAsJsonArray(key);
            String where = p == null ? "" : " (" + p.get(0).getAsInt() + " " + p.get(1).getAsInt() + ")";
            server.getPlayerList().broadcastSystemMessage(Component.literal("🔔 Ołtarz gotowy: ").withStyle(ChatFormatting.AQUA)
                    .append(Component.literal(b == null ? key : b[0]).withStyle(ChatFormatting.GOLD, ChatFormatting.BOLD))
                    .append(Component.literal(" znów czeka na śmiałków" + where).withStyle(ChatFormatting.GRAY)), false);
        }
        data.setDirty();
    }
}
