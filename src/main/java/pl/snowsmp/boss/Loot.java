package pl.snowsmp.boss;

import java.util.List;
import net.minecraft.ChatFormatting;
import net.minecraft.core.Holder;
import net.minecraft.core.component.DataComponents;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.core.registries.Registries;
import net.minecraft.network.chat.Component;
import net.minecraft.resources.ResourceKey;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.entity.Mob;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import net.minecraft.world.item.Rarity;
import net.minecraft.world.item.component.ItemLore;
import net.minecraft.world.item.enchantment.Enchantment;
import net.minecraft.world.item.enchantment.Enchantments;

/** Unikatowe lupy z bossow: nazwany, zaklety przedmiot + trofeum (glowa/blok). */
public final class Loot {
    private Loot() {}

    private static ItemStack named(Item item, String name, ChatFormatting color, String lore) {
        ItemStack s = new ItemStack(item);
        s.set(DataComponents.CUSTOM_NAME, Component.literal(name).withStyle(color, ChatFormatting.BOLD).withStyle(st -> st.withItalic(false)));
        s.set(DataComponents.RARITY, Rarity.EPIC);
        s.set(DataComponents.LORE, new ItemLore(List.of(Component.literal(lore).withStyle(ChatFormatting.GRAY, ChatFormatting.ITALIC),
                Component.literal("SnowSMP 2026").withStyle(ChatFormatting.DARK_AQUA))));
        return s;
    }

    private static ItemStack ench(ServerLevel level, ItemStack s, Object... pairs) {
        var reg = level.registryAccess().lookupOrThrow(Registries.ENCHANTMENT);
        for (int i = 0; i < pairs.length; i += 2) {
            @SuppressWarnings("unchecked")
            Holder<Enchantment> h = reg.getOrThrow((ResourceKey<Enchantment>) pairs[i]);
            s.enchant(h, (Integer) pairs[i + 1]);
        }
        return s;
    }

    private static ItemStack trophy(Item item, String name) {
        ItemStack s = new ItemStack(item);
        s.set(DataComponents.CUSTOM_NAME, Component.literal("Trofeum: " + name).withStyle(ChatFormatting.GOLD).withStyle(st -> st.withItalic(false)));
        return s;
    }

    public static void drop(Mob mob, ServerLevel level) {
        String id = BuiltInRegistries.ENTITY_TYPE.getKey(mob.getType()).getPath();
        ItemStack main;
        ItemStack trophy;
        switch (id) {
            case "zbuntowany_balwan" -> {
                main = ench(level, named(Items.DIAMOND_SHOVEL, "Łopata Zbuntowanego Bałwana", ChatFormatting.AQUA, "Odśnieża wszystko. Nawet sumienie."),
                        Enchantments.EFFICIENCY, 5, Enchantments.UNBREAKING, 3, Enchantments.FORTUNE, 3);
                trophy = trophy(Items.CARVED_PUMPKIN, "Głowa Bałwana");
            }
            case "yeti" -> {
                main = ench(level, named(Items.DIAMOND_AXE, "Topór Yeti", ChatFormatting.WHITE, "Pachnie mokrym futrem."),
                        Enchantments.SHARPNESS, 5, Enchantments.EFFICIENCY, 4, Enchantments.UNBREAKING, 3);
                trophy = trophy(Items.PACKED_ICE, "Kieł Yeti");
                trophy.setCount(16);
            }
            case "krampus" -> {
                main = ench(level, named(Items.NETHERITE_SWORD, "Rózga Krampusa", ChatFormatting.DARK_RED, "Dla niegrzecznych."),
                        Enchantments.SHARPNESS, 5, Enchantments.FIRE_ASPECT, 2, Enchantments.LOOTING, 3);
                trophy = trophy(Items.WITHER_SKELETON_SKULL, "Czaszka Krampusa");
            }
            case "lodowa_wiedzma" -> {
                main = ench(level, named(Items.BOW, "Łuk Lodowej Wiedźmy", ChatFormatting.LIGHT_PURPLE, "Strzały pachną szronem."),
                        Enchantments.POWER, 5, Enchantments.INFINITY, 1, Enchantments.PUNCH, 2, Enchantments.UNBREAKING, 3);
                trophy = trophy(Items.BLUE_ICE, "Serce Zimy");
                trophy.setCount(8);
            }
            case "piernikowy_krol" -> {
                main = ench(level, named(Items.GOLDEN_SWORD, "Berło Króla Pierników", ChatFormatting.GOLD, "Lekko nadgryzione."),
                        Enchantments.SHARPNESS, 5, Enchantments.LOOTING, 3, Enchantments.UNBREAKING, 3, Enchantments.MENDING, 1);
                trophy = trophy(Items.CAKE, "Korona z Piernika");
            }
            case "kraken" -> {
                main = ench(level, named(Items.TRIDENT, "Trójząb Krakena", ChatFormatting.DARK_AQUA, "Wciąż mokry."),
                        Enchantments.LOYALTY, 3, Enchantments.IMPALING, 5, Enchantments.CHANNELING, 1, Enchantments.UNBREAKING, 3);
                trophy = trophy(Items.HEART_OF_THE_SEA, "Oko Krakena");
            }
            case "dziadek_do_orzechow" -> {
                main = ench(level, named(Items.NETHERITE_CHESTPLATE, "Mundur Dziadka do Orzechów", ChatFormatting.RED, "Guziki z prawdziwego złota."),
                        Enchantments.PROTECTION, 4, Enchantments.UNBREAKING, 3, Enchantments.MENDING, 1, Enchantments.THORNS, 2);
                trophy = trophy(Items.TOTEM_OF_UNDYING, "Szczęka Dziadka");
            }
            default -> {
                return;
            }
        }
        mob.spawnAtLocation(main);
        mob.spawnAtLocation(trophy);
    }
}