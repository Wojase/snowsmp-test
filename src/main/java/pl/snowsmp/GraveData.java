package pl.snowsmp;

import java.util.*;
import net.minecraft.core.HolderLookup;
import net.minecraft.nbt.*;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.saveddata.SavedData;

/** Groby w jednym wymiarze. Przedmioty leza w zapisie swiata, wiec nie despawnuja. */
public class GraveData extends SavedData {
    public record Grave(UUID owner, List<ItemStack> items) {}

    public final Map<Long, Grave> graves = new HashMap<>();

    public static GraveData get(ServerLevel level) {
        return level.getDataStorage().computeIfAbsent(
                new SavedData.Factory<>(GraveData::new, GraveData::load, null), "snowsmp_graves");
    }

    private static GraveData load(CompoundTag tag, HolderLookup.Provider reg) {
        GraveData data = new GraveData();
        for (Tag t : tag.getList("graves", Tag.TAG_COMPOUND)) {
            CompoundTag g = (CompoundTag) t;
            List<ItemStack> items = new ArrayList<>();
            for (Tag i : g.getList("items", Tag.TAG_COMPOUND)) {
                ItemStack.parse(reg, i).ifPresent(items::add);
            }
            data.graves.put(g.getLong("pos"), new Grave(g.getUUID("owner"), items));
        }
        return data;
    }

    @Override
    public CompoundTag save(CompoundTag tag, HolderLookup.Provider reg) {
        ListTag list = new ListTag();
        graves.forEach((pos, grave) -> {
            CompoundTag g = new CompoundTag();
            g.putLong("pos", pos);
            g.putUUID("owner", grave.owner());
            ListTag items = new ListTag();
            for (ItemStack s : grave.items()) {
                if (!s.isEmpty()) items.add(s.save(reg));
            }
            g.put("items", items);
            list.add(g);
        });
        tag.put("graves", list);
        return tag;
    }
}
