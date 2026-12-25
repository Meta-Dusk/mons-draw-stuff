"""Court awareness queries: active match detection, hoops, carriers, and balls."""
from __future__ import annotations

from typing import TYPE_CHECKING, Optional
from .ballistics import get_entity_center, get_hoop_rim_center

if TYPE_CHECKING:
    from api import IEntity, IItem, IStructure, IWorld, Pos2D


def is_basketball_active(entity: IEntity) -> bool:
    """Returns True when an active basketball court is on the entity's monitor."""
    world: Optional[IWorld] = entity.world
    if world is None:
        return False
    hoops: list[IStructure] = [s for s in world.active_structures if s.has_tag("hoop")]
    if not hoops:
        return False
    if any(bool(h.custom_data.get("basketball_match", False)) for h in hoops):
        return True
    return any(item.has_tag("ball") for item in world.active_items)


def find_target_hoop(entity: IEntity, team_side: str) -> Optional[IStructure]:
    """Selects the opponent's hoop on the entity's current monitor."""
    world: Optional[IWorld] = entity.world
    if world is None:
        return None
    hoops: list[IStructure] = [
        s for s in world.active_structures if s.has_tag("hoop")
    ]
    if not hoops:
        return None
    if len(hoops) == 1:
        return hoops[0]

    target_side = "right" if team_side == "left" else "left"
    for hoop in hoops:
        if str(hoop.custom_data.get("basketball_side") or "") == target_side:
            return hoop

    hoops_sorted: list[IStructure] = sorted(hoops, key=lambda h: h.x())
    return hoops_sorted[-1] if team_side == "left" else hoops_sorted[0]


def find_opposing_carrier(entity: IEntity, team_tag: str) -> Optional[IEntity]:
    world: Optional[IWorld] = entity.world
    if world is None:
        return None
    for other in world.active_entities:
        if other is entity or other.is_dead or other.has_tag(team_tag):
            continue
        if other.held_item is not None and other.held_item.has_tag("ball"):
            return other
    return None


def find_open_teammate_closer_to_hoop(
    entity: IEntity, team_tag: str, target_hoop: IStructure
) -> Optional[IEntity]:
    world: Optional[IWorld] = entity.world
    if world is None:
        return None
    rim: Pos2D = get_hoop_rim_center(target_hoop)
    my_dist: float = get_entity_center(entity).distance_to(rim)
    best: Optional[IEntity] = None
    best_dist: float = my_dist - 80.0
    for other in world.active_entities:
        if other is entity or other.is_dead or other.held_item is not None:
            continue
        if not other.has_tag(team_tag):
            continue
        d: float = get_entity_center(other).distance_to(rim)
        if d < best_dist:
            best_dist = d
            best = other
    return best


def find_loose_ball(entity: IEntity) -> Optional[IItem]:
    world: Optional[IWorld] = entity.world
    if world is None:
        return None
    if int(entity.custom_data.get("_shoot_cooldown_ms", 0)) > 0:
        return None
    for item in world.active_items:
        if (
            item.has_tag("ball") and
            not item.is_held and
            not item.custom_data.get("_basketball_scored", False)
        ):
            return item
    return None


def find_teammate_carrier(entity: IEntity, team_tag: str) -> Optional[IEntity]:
    world: Optional[IWorld] = entity.world
    if world is None:
        return None
    for other in world.active_entities:
        if other is entity or other.is_dead or not other.has_tag(team_tag):
            continue
        if other.held_item is not None and other.held_item.has_tag("ball"):
            return other
    return None
