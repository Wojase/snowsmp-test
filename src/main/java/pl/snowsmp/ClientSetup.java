package pl.snowsmp;

import net.minecraft.client.renderer.entity.SnowGolemRenderer;
import net.minecraft.client.renderer.entity.ThrownItemRenderer;
import net.neoforged.bus.api.IEventBus;
import net.neoforged.neoforge.client.event.EntityRenderersEvent;
import pl.snowsmp.boss.RebelSnowmanRenderer;

public final class ClientSetup {
    private ClientSetup() {}

    public static void init(IEventBus modBus) {
        modBus.addListener(ClientSetup::renderers);
    }

    private static void renderers(EntityRenderersEvent.RegisterRenderers event) {
        event.registerEntityRenderer(SnowSmp.REBEL_SNOWMAN.get(), RebelSnowmanRenderer::new);
        event.registerEntityRenderer(SnowSmp.MINI_SNOWMAN.get(), c -> new pl.snowsmp.boss.SnowBossRenderer<>(c, "maly_balwan", 0.4f));
        event.registerEntityRenderer(SnowSmp.BOSS_SNOWBALL.get(), ThrownItemRenderer::new);
        event.registerEntityRenderer(SnowSmp.ICE_SHARD.get(), ThrownItemRenderer::new);
        event.registerEntityRenderer(SnowSmp.YETI.get(), c -> new pl.snowsmp.boss.SnowBossRenderer<>(c, "yeti", 1.6f));
        event.registerEntityRenderer(SnowSmp.KRAMPUS.get(), c -> new pl.snowsmp.boss.SnowBossRenderer<>(c, "krampus", 1.0f));
        event.registerEntityRenderer(SnowSmp.ICE_WITCH.get(), c -> new pl.snowsmp.boss.SnowBossRenderer<>(c, "lodowa_wiedzma", 0.8f));
        event.registerEntityRenderer(SnowSmp.GINGER_KING.get(), c -> new pl.snowsmp.boss.SnowBossRenderer<>(c, "piernikowy_krol", 1.0f));
        event.registerEntityRenderer(SnowSmp.NUTCRACKER.get(), c -> new pl.snowsmp.boss.SnowBossRenderer<>(c, "dziadek_do_orzechow", 1.0f));
        event.registerEntityRenderer(SnowSmp.PIERNICZEK.get(), c -> new pl.snowsmp.boss.SnowBossRenderer<>(c, "pierniczek", 0.4f));
        event.registerEntityRenderer(SnowSmp.ELF_GOBLIN.get(), c -> new pl.snowsmp.boss.SnowBossRenderer<>(c, "elf_goblin", 0.4f));
        event.registerEntityRenderer(SnowSmp.LODOWY_DUCH.get(), c -> new pl.snowsmp.boss.SnowBossRenderer<>(c, "lodowy_duch", 0.4f));
        event.registerEntityRenderer(SnowSmp.KRAKEN.get(), c -> new pl.snowsmp.boss.SnowBossRenderer<>(c, "kraken", 2.0f));
    }
}