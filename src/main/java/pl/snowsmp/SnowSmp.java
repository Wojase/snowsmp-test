package pl.snowsmp;

import net.minecraft.core.registries.Registries;
import net.minecraft.world.entity.EntityType;
import net.minecraft.world.entity.MobCategory;
import net.minecraft.world.entity.animal.SnowGolem;
import net.minecraft.world.item.CreativeModeTabs;
import net.minecraft.world.item.Item;
import net.neoforged.api.distmarker.Dist;
import net.neoforged.bus.api.IEventBus;
import net.neoforged.fml.common.Mod;
import net.neoforged.fml.loading.FMLEnvironment;
import net.neoforged.neoforge.common.DeferredSpawnEggItem;
import net.neoforged.neoforge.common.NeoForge;
import net.neoforged.neoforge.event.BuildCreativeModeTabContentsEvent;
import net.neoforged.neoforge.event.entity.EntityAttributeCreationEvent;
import net.neoforged.neoforge.registries.DeferredHolder;
import net.neoforged.neoforge.registries.DeferredItem;
import net.neoforged.neoforge.registries.DeferredRegister;
import pl.snowsmp.boss.BossSnowball;
import pl.snowsmp.boss.MiniSnowman;
import pl.snowsmp.boss.RebelSnowman;

@Mod(SnowSmp.MODID)
public class SnowSmp {
    public static final String MODID = "snowsmp";

    public static final DeferredRegister<EntityType<?>> ENTITIES = DeferredRegister.create(Registries.ENTITY_TYPE, MODID);
    public static final DeferredRegister.Items ITEMS = DeferredRegister.createItems(MODID);

    public static final DeferredHolder<EntityType<?>, EntityType<RebelSnowman>> REBEL_SNOWMAN = ENTITIES.register(
            "zbuntowany_balwan", () -> EntityType.Builder.of(RebelSnowman::new, MobCategory.MONSTER)
                    .sized(1.6f, 2.7f).clientTrackingRange(10).build("zbuntowany_balwan"));
    public static final DeferredHolder<EntityType<?>, EntityType<MiniSnowman>> MINI_SNOWMAN = ENTITIES.register(
            "maly_balwan", () -> EntityType.Builder.<MiniSnowman>of(MiniSnowman::new, MobCategory.MONSTER)
                    .sized(0.6f, 1.3f).clientTrackingRange(8).build("maly_balwan"));
    public static final DeferredHolder<EntityType<?>, EntityType<BossSnowball>> BOSS_SNOWBALL = ENTITIES.register(
            "boss_snowball", () -> EntityType.Builder.<BossSnowball>of(BossSnowball::new, MobCategory.MISC)
                    .sized(0.25f, 0.25f).clientTrackingRange(4).updateInterval(10).build("boss_snowball"));


    public static final DeferredHolder<EntityType<?>, EntityType<pl.snowsmp.boss.Yeti>> YETI = boss("yeti", pl.snowsmp.boss.Yeti::new, 2.2f, 3.6f);
    public static final DeferredHolder<EntityType<?>, EntityType<pl.snowsmp.boss.Krampus>> KRAMPUS = boss("krampus", pl.snowsmp.boss.Krampus::new, 1.4f, 3.2f);
    public static final DeferredHolder<EntityType<?>, EntityType<pl.snowsmp.boss.IceWitch>> ICE_WITCH = boss("lodowa_wiedzma", pl.snowsmp.boss.IceWitch::new, 1.0f, 2.6f);
    public static final DeferredHolder<EntityType<?>, EntityType<pl.snowsmp.boss.GingerKing>> GINGER_KING = boss("piernikowy_krol", pl.snowsmp.boss.GingerKing::new, 1.4f, 3.0f);
    public static final DeferredHolder<EntityType<?>, EntityType<pl.snowsmp.boss.Kraken>> KRAKEN = boss("kraken", pl.snowsmp.boss.Kraken::new, 3.0f, 3.0f);

    private static <T extends net.minecraft.world.entity.Entity> DeferredHolder<EntityType<?>, EntityType<T>> boss(
            String name, EntityType.EntityFactory<T> factory, float w, float h) {
        return ENTITIES.register(name, () -> EntityType.Builder.of(factory, MobCategory.MONSTER)
                .sized(w, h).clientTrackingRange(10).fireImmune().build(name));
    }

    public static final DeferredHolder<EntityType<?>, EntityType<pl.snowsmp.boss.Nutcracker>> NUTCRACKER = boss("dziadek_do_orzechow", pl.snowsmp.boss.Nutcracker::new, 1.3f, 3.3f);
    public static final DeferredHolder<EntityType<?>, EntityType<pl.snowsmp.boss.SnowMinion>> PIERNICZEK = minion("pierniczek", 0.6f, 1.1f);
    public static final DeferredHolder<EntityType<?>, EntityType<pl.snowsmp.boss.SnowMinion>> ELF_GOBLIN = minion("elf_goblin", 0.6f, 1.6f);
    public static final DeferredHolder<EntityType<?>, EntityType<pl.snowsmp.boss.SnowMinion>> LODOWY_DUCH = minion("lodowy_duch", 0.6f, 1.4f);

    private static DeferredHolder<EntityType<?>, EntityType<pl.snowsmp.boss.SnowMinion>> minion(String name, float w, float h) {
        return ENTITIES.register(name, () -> EntityType.Builder.<pl.snowsmp.boss.SnowMinion>of(pl.snowsmp.boss.SnowMinion::new, MobCategory.MONSTER)
                .sized(w, h).clientTrackingRange(8).build(name));
    }

    public static final DeferredItem<Item> REBEL_EGG = ITEMS.register("zbuntowany_balwan_spawn_egg",
            () -> new DeferredSpawnEggItem(REBEL_SNOWMAN, 0xF4F7FB, 0xC0392B, new Item.Properties()));

    public static Pvp PVP;

    public SnowSmp(IEventBus modBus) {
        ENTITIES.register(modBus);
        ITEMS.register(modBus);
        modBus.addListener(SnowSmp::attributes);
        modBus.addListener(SnowSmp::creativeTabs);
        if (FMLEnvironment.dist == Dist.CLIENT) {
            ClientSetup.init(modBus);
        }
        PVP = new Pvp();
        NeoForge.EVENT_BUS.register(new Graves());
        NeoForge.EVENT_BUS.register(PVP);
        NeoForge.EVENT_BUS.register(new Tab());
        NeoForge.EVENT_BUS.register(new Bosses());
        NeoForge.EVENT_BUS.register(new Altars());
        if (net.neoforged.fml.ModList.get().isLoaded("create")) {
            NeoForge.EVENT_BUS.register(new pl.snowsmp.metro.Metro());
        }
    }

    private static void attributes(EntityAttributeCreationEvent event) {
        event.put(REBEL_SNOWMAN.get(), RebelSnowman.createAttributes().build());
        event.put(MINI_SNOWMAN.get(), SnowGolem.createAttributes().build());
        event.put(YETI.get(), pl.snowsmp.boss.Yeti.createAttributes().build());
        event.put(KRAMPUS.get(), pl.snowsmp.boss.Krampus.createAttributes().build());
        event.put(ICE_WITCH.get(), pl.snowsmp.boss.IceWitch.createAttributes().build());
        event.put(GINGER_KING.get(), pl.snowsmp.boss.GingerKing.createAttributes().build());
        event.put(KRAKEN.get(), pl.snowsmp.boss.Kraken.createAttributes().build());
        event.put(NUTCRACKER.get(), pl.snowsmp.boss.Nutcracker.createAttributes().build());
        event.put(PIERNICZEK.get(), pl.snowsmp.boss.SnowMinion.attrs(20, 4, 0.30).build());
        event.put(ELF_GOBLIN.get(), pl.snowsmp.boss.SnowMinion.attrs(18, 5, 0.33).build());
        event.put(LODOWY_DUCH.get(), pl.snowsmp.boss.SnowMinion.attrs(22, 4, 0.30).build());
    }

    private static void creativeTabs(BuildCreativeModeTabContentsEvent event) {
        if (event.getTabKey() == CreativeModeTabs.SPAWN_EGGS) {
            event.accept(REBEL_EGG.get());
        }
    }
}