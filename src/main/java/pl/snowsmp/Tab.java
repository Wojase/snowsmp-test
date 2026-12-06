package pl.snowsmp;

import java.time.LocalDate;
import java.time.LocalTime;
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;
import java.time.temporal.ChronoUnit;
import java.util.ArrayList;
import java.util.List;
import net.minecraft.ChatFormatting;
import net.minecraft.network.chat.Component;
import net.minecraft.network.chat.numbers.BlankFormat;
import net.minecraft.network.protocol.game.ClientboundTabListPacket;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.scores.DisplaySlot;
import net.minecraft.world.scores.Objective;
import net.minecraft.world.scores.ScoreHolder;
import net.minecraft.world.scores.Scoreboard;
import net.minecraft.world.scores.criteria.ObjectiveCriteria;
import net.neoforged.bus.api.SubscribeEvent;
import net.neoforged.neoforge.event.tick.ServerTickEvent;

/** Naglowek i stopka listy graczy (TAB) oraz scoreboard z boku ekranu. */
public class Tab {
    private static final ZoneId ZONE = ZoneId.of("Europe/Warsaw");
    private static final DateTimeFormatter HOUR = DateTimeFormatter.ofPattern("HH:mm");
    private List<String> lines = new ArrayList<>();
    private boolean fresh = true;

    @SubscribeEvent
    public void onTick(ServerTickEvent.Post event) {
        MinecraftServer server = event.getServer();
        if (server.getTickCount() % 20 != 0) {
            return;
        }
        LocalDate today = LocalDate.now(ZONE);
        LocalDate eve = LocalDate.of(today.getYear(), 12, 24);
        if (today.isAfter(eve)) {
            eve = eve.plusYears(1);
        }
        long days = ChronoUnit.DAYS.between(today, eve);
        String wigilia = days == 0 ? "Wigilia jest DZIŚ!" : "Do Wigilii: " + days + (days == 1 ? " dzień" : " dni");
        boolean pvp = SnowSmp.PVP != null && SnowSmp.PVP.active();
        int online = server.getPlayerCount();

        Component header = Component.literal("\n❄ SnowSMP ❄\n").withStyle(ChatFormatting.AQUA, ChatFormatting.BOLD)
                .append(Component.literal("Wesołych Świąt!\n").withStyle(ChatFormatting.RED));
        for (ServerPlayer player : server.getPlayerList().getPlayers()) {
            Component footer = Component.literal("\n" + wigilia + "\n").withStyle(ChatFormatting.GOLD)
                    .append(Component.literal("Graczy: " + online + "   PvP: ").withStyle(ChatFormatting.GRAY))
                    .append(Component.literal(pvp ? "WŁĄCZONE" : "wyłączone").withStyle(pvp ? ChatFormatting.RED : ChatFormatting.GREEN))
                    .append(Component.literal("   Ping: " + player.connection.latency() + " ms\n").withStyle(ChatFormatting.GRAY));
            player.connection.send(new ClientboundTabListPacket(header, footer));
        }
        sidebar(server, wigilia, pvp, online);
    }

    private void sidebar(MinecraftServer server, String wigilia, boolean pvp, int online) {
        Scoreboard board = server.getScoreboard();
        Objective obj = board.getObjective("snowsmp");
        if (fresh && obj != null) {
            board.removeObjective(obj);
            obj = null;
        }
        fresh = false;
        if (obj == null) {
            obj = board.addObjective("snowsmp", ObjectiveCriteria.DUMMY,
                    Component.literal("❄ SnowSMP ❄").withStyle(ChatFormatting.AQUA, ChatFormatting.BOLD),
                    ObjectiveCriteria.RenderType.INTEGER, false, BlankFormat.INSTANCE);
            board.setDisplayObjective(DisplaySlot.SIDEBAR, obj);
            lines = new ArrayList<>();
        }
        List<String> now = List.of(
                "§7" + LocalTime.now(ZONE).format(HOUR),
                "§6" + wigilia,
                "§fGraczy: §b" + online,
                pvp ? "§cPvP: WŁĄCZONE" : "§aPvP: wyłączone",
                "§8Wesołych Świąt!");
        if (now.equals(lines)) {
            return;
        }
        for (String old : lines) {
            board.resetSinglePlayerScore(ScoreHolder.forNameOnly(old), obj);
        }
        for (int i = 0; i < now.size(); i++) {
            board.getOrCreatePlayerScore(ScoreHolder.forNameOnly(now.get(i)), obj).set(now.size() - i);
        }
        lines = new ArrayList<>(now);
    }
}