package pl.snowsmp.boss;

import net.minecraft.client.renderer.entity.EntityRendererProvider;
import net.minecraft.resources.ResourceLocation;
import pl.snowsmp.SnowSmp;
import software.bernie.geckolib.model.DefaultedEntityGeoModel;
import software.bernie.geckolib.renderer.GeoEntityRenderer;

public class RebelSnowmanRenderer extends GeoEntityRenderer<RebelSnowman> {
    public RebelSnowmanRenderer(EntityRendererProvider.Context context) {
        super(context, new DefaultedEntityGeoModel<>(ResourceLocation.fromNamespaceAndPath(SnowSmp.MODID, "zbuntowany_balwan")));
        this.shadowRadius = 1.0f;
    }
}