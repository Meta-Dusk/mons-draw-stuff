from __future__ import annotations

from typing import TYPE_CHECKING, Optional

from animations import Animations
from api import BaseEntityBehavior, EntityState, ParticlePresets, is_item
from pack import (
    get_basketball_seek_target,
    handle_basketball_collision,
    pick_basketball_item,
    tick_basketball_cooldowns,
    try_basketball_decision,
)

if TYPE_CHECKING:
    from api import IBaseEntity, IEntity, IItem, Pos2D, SeekTarget

_TEAM_SIDE = "left"
_TEAM_TAG = "miku"


class MikuBehavior(BaseEntityBehavior):
    def on_spawn(self, entity: IEntity) -> None:
        self._pp: Optional[ParticlePresets] = None
        if entity.world is not None:
            self._pp = ParticlePresets(entity.world.particle_manager)
        entity.say("Miku dayo~ 🙍‍♀️📢🔥", duration_ms=2000)
        entity.play_animation(Animations.MOVE)
        self._gift_delay_max: int = 2
        self._gift_delay_count: int = self._gift_delay_max

    def on_update(self, entity: IEntity, dt: int) -> None:
        tick_basketball_cooldowns(entity, dt)

    def on_speak(self, entity: IEntity, text: str) -> None:
        if entity.state == EntityState.IDLE:
            entity.play_animation(Animations.YAP)
        elif entity.state == EntityState.FALLING:
            entity.play_animation(Animations.CHEER)

    def on_seek(self, entity: IEntity) -> Optional[IBaseEntity | Pos2D | SeekTarget] | bool:
        return get_basketball_seek_target(entity, _TEAM_SIDE, _TEAM_TAG)

    def on_seek_item(
        self, entity: IEntity, available_items: list[IItem]
    ) -> Optional[IItem] | bool:
        return pick_basketball_item(entity, available_items)

    def on_decision_tick(self, entity: IEntity) -> bool:
        if try_basketball_decision(
            entity,
            _TEAM_SIDE,
            _TEAM_TAG,
            Animations.DANCE,
            "💁‍♀️🏀 HUSS HUSS HUSS! 🙋‍♀️💨🏀",
            self._pp,
        ):
            return True

        if entity.held_item is not None and entity.held_item.has_tag("gift"):
            if self._gift_delay_count > 0:
                if self._gift_delay_count == 1:
                    entity.say("I wonder what's inside my gift? <g>(☆▽☆)</g>")
                self._gift_delay_count -= 1
                return False
            entity.target_pos = None
            entity.say("Time to open it!")
            entity.play_animation(Animations.YAP)
            entity.held_item.use(entity)
            self._gift_delay_count = self._gift_delay_max
            return True

        return False
    
    def _handle_gift_collision(
        self, entity: IEntity, other: IBaseEntity
    ) -> Optional[bool]:
        if is_item(other) and other.has_tag("gift"):
            if entity.held_item is None and not other.is_held:
                other.pick_up(entity)
                entity.say("A gift, just for me? (/≧▽≦)/")
            return True
        return None
    
    def on_collision(self, entity: IEntity, other: IBaseEntity) -> bool:
        result: Optional[bool] = handle_basketball_collision(
            entity,
            other,
            _TEAM_TAG,
            Animations.DANCE,
            self._pp,
        )
        if result is None:
            result = self._handle_gift_collision(entity, other)
        return result if result is not None else False
