package pl.snowsmp.boss;

import net.minecraft.client.renderer.entity.EntityRendererProvider;
import net.minecraft.resources.ResourceLocation;
import pl.snowsmp.SnowSmp;
import software.bernie.geckolib.model.DefaultedEntityGeoModel;
import software.bernie.geckolib.renderer.GeoEntityRenderer;

public class SnowBossRenderer<T extends net.minecraft.world.entity.Entity & software.bernie.geckolib.animatable.GeoEntity> extends GeoEntityRenderer<T> {
    public SnowBossRenderer(EntityRendererProvider.Context context, String model, float shadow) {
        super(context, new DefaultedEntityGeoModel<>(ResourceLocation.fromNamespaceAndPath(SnowSmp.MODID, model)));
        this.shadowRadius = shadow;
    }
}