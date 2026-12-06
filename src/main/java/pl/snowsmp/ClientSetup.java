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
        event.registerEntityRenderer(SnowSmp.MINI_SNOWMAN.get(), SnowGolemRenderer::new);
        event.registerEntityRenderer(SnowSmp.BOSS_SNOWBALL.get(), ThrownItemRenderer::new);
    }
}