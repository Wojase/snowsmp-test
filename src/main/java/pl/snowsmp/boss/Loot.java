package pl.snowsmp.boss;

import java.util.ArrayList;
import java.util.List;
import net.minecraft.ChatFormatting;
import net.minecraft.core.component.DataComponents;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.entity.Mob;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import pl.snowsmp.SnowSmp;

/** Unikatowe lupy z bossow: wlasna bron (model 3D, efekt specjalny) + trofeum. Yeti dodatkowo buty na szybkosc. */
public final class Loot {
    private Loot() {}

    private static ItemStack trophy(Item item, int count, String name) {
        ItemStack s = new ItemStack(item, count);
        s.set(DataComponents.CUSTOM_NAME, Component.literal("Trofeum: " + name).withStyle(ChatFormatting.GOLD).withStyle(st -> st.withItalic(false)));
        return s;
    }

    public static List<ItemStack> forBoss(String id) {
        List<ItemStack> out = new ArrayList<>();
        switch (id) {
            case "zbuntowany_balwan" -> {
                out.add(new ItemStack(SnowSmp.SNIEZNA_SZABLA.get()));
                out.add(trophy(Items.CARVED_PUMPKIN, 1, "Głowa Bałwana"));
            }
            case "yeti" -> {
                out.add(new ItemStack(SnowSmp.MLOT_YETI.get()));
                out.add(new ItemStack(SnowSmp.BUTY_YETI.get()));
                out.add(trophy(Items.PACKED_ICE, 16, "Kieł Yeti"));
            }
            case "krampus" -> {
                out.add(new ItemStack(SnowSmp.ROZGA_KRAMPUSA.get()));
                out.add(trophy(Items.WITHER_SKELETON_SKULL, 1, "Czaszka Krampusa"));
            }
            case "lodowa_wiedzma" -> {
                out.add(new ItemStack(SnowSmp.BERLO_WIEDZMY.get()));
                out.add(trophy(Items.BLUE_ICE, 8, "Serce Zimy"));
            }
            case "piernikowy_krol" -> {
                out.add(new ItemStack(SnowSmp.PIERNIKOWY_MIECZ.get()));
                out.add(trophy(Items.CAKE, 1, "Korona z Piernika"));
            }
            case "kraken" -> {
                out.add(new ItemStack(SnowSmp.KIEL_KRAKENA.get()));
                out.add(trophy(Items.HEART_OF_THE_SEA, 1, "Oko Krakena"));
            }
            case "dziadek_do_orzechow" -> {
                out.add(new ItemStack(SnowSmp.SZABLA_DZIADKA.get()));
                out.add(trophy(Items.TOTEM_OF_UNDYING, 1, "Szczęka Dziadka"));
            }
            default -> { }
        }
        return out;
    }

    public static void drop(Mob mob, ServerLevel level) {
        String id = BuiltInRegistries.ENTITY_TYPE.getKey(mob.getType()).getPath();
        for (ItemStack s : forBoss(id)) {
            mob.spawnAtLocation(s);
        }
    }
}
