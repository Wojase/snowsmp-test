package pl.snowsmp;

import net.neoforged.fml.common.Mod;
import net.neoforged.neoforge.common.NeoForge;

@Mod("snowsmp")
public class SnowSmp {
    public SnowSmp() {
        NeoForge.EVENT_BUS.register(new Graves());
        NeoForge.EVENT_BUS.register(new Pvp());
    }
}
