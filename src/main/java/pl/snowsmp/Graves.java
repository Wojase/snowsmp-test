package pl.snowsmp;

import java.util.*;
import net.minecraft.core.BlockPos;
import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.entity.item.ItemEntity;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.block.Blocks;
import net.neoforged.bus.api.EventPriority;
import net.neoforged.bus.api.SubscribeEvent;
import net.neoforged.neoforge.event.entity.living.LivingDropsEvent;
import net.neoforged.neoforge.event.entity.player.PlayerInteractEvent;
import net.neoforged.neoforge.event.level.BlockEvent;
import net.neoforged.neoforge.event.level.ExplosionEvent;

public class Graves {
    /** Jaka czesc stackowalnych stackow przepada. Narzedzia i zbroja sa bezpieczne. */
    private static final double LOSS = 0.15;

    @SubscribeEvent(priority = EventPriority.LOWEST)
    public void onDrops(LivingDropsEvent event) {
        if (!(event.getEntity() instanceof ServerPlayer player) || event.getDrops().isEmpty()) return;
        ServerLevel level = player.serverLevel();

        List<ItemStack> safe = new ArrayList<>();
        List<ItemStack> stackable = new ArrayList<>();
        for (ItemEntity drop : event.getDrops()) {
            ItemStack s = drop.getItem().copy();
            (s.getMaxStackSize() > 1 ? stackable : safe).add(s);
        }
        Collections.shuffle(stackable);
        int lost = (int) (stackable.size() * LOSS);
        safe.addAll(stackable.subList(lost, stackable.size()));

        BlockPos pos = findSpot(level, player.blockPosition());
        if (pos == null) return; // brak miejsca: zwykly drop jak w vanilli

        level.setBlockAndUpdate(pos, Blocks.LODESTONE.defaultBlockState());
        GraveData data = GraveData.get(level);
        data.graves.put(pos.asLong(), new GraveData.Grave(player.getUUID(), safe));
        data.setDirty();
        event.setCanceled(true);

        player.sendSystemMessage(Component.literal("Twoj grob: " + pos.getX() + " " + pos.getY() + " "
                + pos.getZ() + " (" + level.dimension().location() + "). Przepadlo stackow: " + lost));
    }

    private static BlockPos findSpot(ServerLevel level, BlockPos start) {
        int y = Math.max(level.getMinBuildHeight() + 1, Math.min(start.getY(), level.getMaxBuildHeight() - 1));
        for (BlockPos p = new BlockPos(start.getX(), y, start.getZ()); p.getY() < level.getMaxBuildHeight(); p = p.above()) {
            if (level.getBlockState(p).canBeReplaced()) return p;
        }
        return null;
    }

    @SubscribeEvent
    public void onUse(PlayerInteractEvent.RightClickBlock event) {
        if (!(event.getLevel() instanceof ServerLevel level) || !(event.getEntity() instanceof ServerPlayer player)) return;
        GraveData data = GraveData.get(level);
        GraveData.Grave grave = data.graves.get(event.getPos().asLong());
        if (grave == null) return;
        event.setCanceled(true);
        if (!grave.owner().equals(player.getUUID()) && !player.hasPermissions(2)) {
            player.sendSystemMessage(Component.literal("To nie twoj grob."));
            return;
        }
        data.graves.remove(event.getPos().asLong());
        data.setDirty();
        level.removeBlock(event.getPos(), false);
        for (ItemStack s : grave.items()) {
            if (!player.getInventory().add(s)) player.drop(s, false);
        }
    }

    @SubscribeEvent
    public void onBreak(BlockEvent.BreakEvent event) {
        if (event.getLevel() instanceof ServerLevel level
                && GraveData.get(level).graves.containsKey(event.getPos().asLong())) {
            event.setCanceled(true);
        }
    }

    @SubscribeEvent
    public void onExplosion(ExplosionEvent.Detonate event) {
        if (event.getLevel() instanceof ServerLevel level) {
            GraveData data = GraveData.get(level);
            event.getAffectedBlocks().removeIf(p -> data.graves.containsKey(p.asLong()));
        }
    }
}
