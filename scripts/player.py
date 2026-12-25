"""Basketball player AI: cooldowns, dribble wind-up, shooting, passing, steals."""
from __future__ import annotations

import random
from typing import TYPE_CHECKING, Optional

from api import DotShape, Pos2D, SeekTarget, is_entity, is_item

from .ballistics import (
    IDEAL_SHOOT_DIST,
    SHOOT_MAX_DIST,
    SHOOT_MIN_DIST,
    compute_shot_velocity,
    get_entity_center,
    get_hoop_rim_center,
)
from .court import (
    find_loose_ball,
    find_open_teammate_closer_to_hoop,
    find_opposing_carrier,
    find_target_hoop,
    find_teammate_carrier,
    is_basketball_active,
)

if TYPE_CHECKING:
    from api import IBaseEntity, IEntity, IItem, IStructure, ParticlePresets

SHOOT_COOLDOWN_MS: int = 750
STEAL_COOLDOWN_MS: int = 1200
DRIBBLE_DURATION_MS: int = 1100
DRIBBLE_COOLDOWN_MS: int = 2000
DRIBBLE_GUARD_MS: int = 1600
ACTIVE_AI_INTERVAL_MS: int = 350
DEFAULT_AI_INTERVAL_MS: int = 2500


def _clear_dribble_state(entity: IEntity) -> None:
    entity.custom_data["_is_dribbling"] = False
    entity.custom_data["_dribble_guard_ms"] = 0


def tick_basketball_cooldowns(entity: IEntity, dt: int) -> None:
    """Updates cooldown timers and keeps AI responsive during active matches."""
    for key in (
        "_shoot_cooldown_ms",
        "_steal_cooldown_ms",
        "_dribble_cooldown_ms",
        "_dribble_guard_ms",
    ):
        rem: int = int(entity.custom_data.get(key, 0))
        if rem > 0:
            entity.custom_data[key] = max(0, rem - dt)

    if entity.custom_data.get("_is_dribbling", False):
        held: Optional[IItem] = entity.held_item
        if held is None or not held.has_tag("ball"):
            _clear_dribble_state(entity)
        elif int(entity.custom_data.get("_dribble_guard_ms", 0)) <= 0:
            _clear_dribble_state(entity)
            entity.custom_data["_dribble_cooldown_ms"] = DRIBBLE_COOLDOWN_MS

    active: bool = is_basketball_active(entity)
    entity.ai_override = active
    entity.ai_decision_interval_ms = (
        ACTIVE_AI_INTERVAL_MS if active else DEFAULT_AI_INTERVAL_MS
    )


def get_basketball_seek_target(
    entity: IEntity, team_side: str, team_tag: str
) -> Optional[SeekTarget]:
    """Directs carriers into shooting range and off-ball players to chase/space."""
    held: Optional[IItem] = entity.held_item
    if held is not None and held.has_tag("ball"):
        hoop: Optional[IStructure] = find_target_hoop(entity, team_side)
        if hoop is None or entity.world is None:
            return None
        rim: Pos2D = get_hoop_rim_center(hoop)
        my_pos: Pos2D = get_entity_center(entity)
        dist: float = abs(rim.x - my_pos.x)
        if SHOOT_MIN_DIST <= dist <= SHOOT_MAX_DIST:
            return None
        court_dir: float = -1.0 if rim.x > entity.world.bounds.width * 0.5 else 1.0
        spot_x: float = max(
            48.0,
            min(
                entity.world.bounds.width - 48.0,
                rim.x + court_dir * IDEAL_SHOOT_DIST,
            ),
        )
        return SeekTarget(Pos2D(spot_x, my_pos.y), stop_distance=24.0)

    if held is not None:
        return None

    loose_ball: Optional[IItem] = find_loose_ball(entity)
    if loose_ball is not None:
        return SeekTarget(loose_ball, stop_distance=4.0)

    carrier: Optional[IEntity] = find_opposing_carrier(entity, team_tag)
    if carrier is not None:
        return SeekTarget(carrier, stop_distance=10.0)

    teammate_carrier: Optional[IEntity] = find_teammate_carrier(entity, team_tag)
    if teammate_carrier is not None:
        hoop: Optional[IStructure] = find_target_hoop(entity, team_side)
        if hoop is not None and entity.world is not None:
            rim = get_hoop_rim_center(hoop)
            my_pos = get_entity_center(entity)
            court_dir = -1.0 if rim.x > entity.world.bounds.width * 0.5 else 1.0
            open_x: float = max(
                64.0,
                min(
                    entity.world.bounds.width - 64.0,
                    rim.x + court_dir * (IDEAL_SHOOT_DIST * 0.72),
                ),
            )
            if abs(my_pos.x - open_x) > 40.0:
                return SeekTarget(Pos2D(open_x, my_pos.y), stop_distance=24.0)
    return None


def pick_basketball_item(
    entity: IEntity, available_items: list[IItem]
) -> Optional[IItem]:
    if entity.held_item is not None:
        return None
    can_chase_ball: bool = int(entity.custom_data.get("_shoot_cooldown_ms", 0)) <= 0
    if can_chase_ball:
        for item in available_items:
            if (
                item.has_tag("ball") and
                not item.is_held and
                not item.custom_data.get("_basketball_scored", False)
            ):
                return item
    for item in available_items:
        if item.has_tag("gift") and not item.is_held:
            return item
    return None


def execute_shot(
    entity: IEntity, team_side: str, pp: Optional[ParticlePresets]
) -> None:
    """Releases the held basketball toward the opponent's hoop (or freestyle arc)."""
    _clear_dribble_state(entity)
    ball: Optional[IItem] = entity.held_item
    if ball is None or not ball.has_tag("ball"):
        return

    hoop: Optional[IStructure] = find_target_hoop(entity, team_side)
    start_pos: Pos2D = get_entity_center(ball)
    if hoop is not None:
        rim: Pos2D = get_hoop_rim_center(hoop)
        dx: float = rim.x - get_entity_center(entity).x
        if (dx < 0.0) != entity.facing_left:
            entity.flip()
        vx, vy = compute_shot_velocity(start_pos, rim, add_variance=True)
    else:
        facing: float = -1.0 if entity.facing_left else 1.0
        vx: float = facing * random.uniform(10.0, 22.0)
        vy: float = -random.uniform(22.0, 36.0)

    entity.jump()
    ball.drop()
    ball.velocity_x = vx
    ball.velocity_y = vy
    ball.remove_tag("passed")
    entity.custom_data["_shoot_cooldown_ms"] = SHOOT_COOLDOWN_MS

    if pp is not None:
        pp.spark_impact(
            texture=DotShape(5, "white"), pos=ball.position(), count=10
        )


def _pass_ball_to_teammate(
    entity: IEntity, teammate: IEntity, pp: Optional[ParticlePresets]
) -> bool:
    ball: Optional[IItem] = entity.held_item
    if ball is None or not ball.has_tag("ball"):
        return False
    if teammate.held_item is not None or ball.has_tag("passed"):
        return False

    _clear_dribble_state(entity)
    start: Pos2D = get_entity_center(ball)
    dest: Pos2D = get_entity_center(teammate)
    dx: float = dest.x - start.x
    if (dx < 0.0) != entity.facing_left:
        entity.flip()

    ball.drop()
    ball.add_tag("passed")
    ball.velocity_x = max(-24.0, min(24.0, dx / 22.0))
    ball.velocity_y = -14.0
    entity.custom_data["_shoot_cooldown_ms"] = SHOOT_COOLDOWN_MS
    entity.say("Pass!", duration_ms=900)
    if pp is not None:
        pp.spark_impact(
            texture=DotShape(4, "#38bdf8"), pos=ball.position(), count=8
        )
    return True


def _face_hoop_if_present(
    entity: IEntity, hoop: Optional[IStructure]
) -> None:
    if hoop is None:
        return
    rim: Pos2D = get_hoop_rim_center(hoop)
    my_pos: Pos2D = get_entity_center(entity)
    if (rim.x < my_pos.x) != entity.facing_left:
        entity.flip()


def try_basketball_decision(
    entity: IEntity,
    team_side: str,
    team_tag: str,
    dance_anim: str,
    dribble_line: str,
    pp: Optional[ParticlePresets],
) -> bool:
    """Runs shot/pass decisions using the speech `on_finished` callback with cooldowns."""
    held: Optional[IItem] = entity.held_item
    if held is None or not held.has_tag("ball"):
        return False

    hoop: Optional[IStructure] = find_target_hoop(entity, team_side)
    # Never re-spam the dribble bubble while one is already active.
    if entity.custom_data.get("_is_dribbling", False):
        _face_hoop_if_present(entity, hoop)
        entity.target_pos = None
        return True

    if hoop is not None:
        teammate: Optional[IEntity] = find_open_teammate_closer_to_hoop(
            entity, team_tag, hoop
        )
        if teammate is not None and random.random() < 0.45:
            if _pass_ball_to_teammate(entity, teammate, pp):
                entity.play_animation(dance_anim)
                return True

        rim: Pos2D = get_hoop_rim_center(hoop)
        my_pos: Pos2D = get_entity_center(entity)
        dist: float = abs(rim.x - my_pos.x)
        if dist < SHOOT_MIN_DIST or dist > SHOOT_MAX_DIST:
            return False
        _face_hoop_if_present(entity, hoop)

    in_match: bool = is_basketball_active(entity)
    if not in_match and random.random() > 0.72:
        return False

    # Respect dribble cooldown: take a quick shot during an active match instead of spamming.
    if int(entity.custom_data.get("_dribble_cooldown_ms", 0)) > 0:
        if in_match:
            execute_shot(entity, team_side, pp)
            return True
        return False

    entity.target_pos = None
    entity.custom_data["_is_dribbling"] = True
    entity.custom_data["_dribble_guard_ms"] = DRIBBLE_GUARD_MS
    entity.custom_data["_dribble_cooldown_ms"] = DRIBBLE_COOLDOWN_MS

    def _on_dribble_finished() -> None:
        if not entity.custom_data.get("_is_dribbling", False):
            return
        execute_shot(entity, team_side, pp)

    entity.say(
        dribble_line,
        duration_ms=DRIBBLE_DURATION_MS,
        on_finished=_on_dribble_finished,
    )
    entity.play_animation(dance_anim)
    return True


def handle_basketball_collision(
    entity: IEntity,
    other: IBaseEntity,
    team_tag: str,
    dance_anim: str,
    pp: Optional[ParticlePresets],
) -> Optional[bool]:
    """Handles ball pickups, rebounds, teammate passes, and opponent steals."""
    if is_item(other):
        if entity.held_item is not None:
            return None
        if other.has_tag("ball"):
            if (
                int(entity.custom_data.get("_shoot_cooldown_ms", 0)) > 0 or
                other.custom_data.get("_basketball_scored", False)
            ):
                return False
            if other.velocity_y >= -8.0:
                other.pick_up(entity)
                return True
            return False
        return None

    if not is_entity(other):
        return None

    # Steal attempt from opposing team carrier
    if (
        entity.held_item is None and
        not other.has_tag(team_tag) and
        other.held_item is not None and
        other.held_item.has_tag("ball") and
        int(entity.custom_data.get("_steal_cooldown_ms", 0)) <= 0
    ):
        entity.custom_data["_steal_cooldown_ms"] = STEAL_COOLDOWN_MS
        if random.random() < 0.35:
            ball: Optional[IItem] = other.held_item
            _clear_dribble_state(other)
            ball.drop(other)
            if ball.pick_up(entity):
                entity.say("Steal!", duration_ms=900)
                if pp is not None:
                    pp.spark_impact(
                        texture=DotShape(4, "#fb7185"),
                        pos=ball.position(),
                        count=8,
                    )
                return True
        return None

    # Pass to an open teammate on contact
    if (
        entity.held_item is not None and
        entity.held_item.has_tag("ball") and
        other.has_tag(team_tag) and
        other.held_item is None and
        random.random() < 0.4
    ):
        if _pass_ball_to_teammate(entity, other, pp):
            entity.play_animation(dance_anim)
            return True

    return None
