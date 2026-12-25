"""Ballistic shot-solving and entity/hoop center geometry helpers."""
from __future__ import annotations

import random
from typing import TYPE_CHECKING

from api import Pos2D

if TYPE_CHECKING:
    from api import IBaseEntity, IStructure, Rect2D

GRAVITY: float = 0.8
AIR_DAMPING: float = 0.985
SHOOT_MIN_DIST: float = 95.0
SHOOT_MAX_DIST: float = 470.0
IDEAL_SHOOT_DIST: float = 225.0


def get_entity_center(obj: IBaseEntity) -> Pos2D:
    boxes: list[Rect2D] = obj.get_hitboxes("body", world=True)
    if boxes:
        r: Rect2D = boxes[0]
        return Pos2D(r.x + r.width * 0.5, r.y + r.height * 0.5)
    return Pos2D(obj.x() + obj.width() * 0.5, obj.y() + obj.height() * 0.5)


def get_hoop_rim_center(hoop: IStructure) -> Pos2D:
    boxes: list[Rect2D] = hoop.get_hitboxes("hoop", world=True)
    if boxes:
        r: Rect2D = boxes[0]
        return Pos2D(r.x + r.width * 0.5, r.y + r.height * 0.35)
    return Pos2D(hoop.x() + hoop.width() * 0.5, hoop.y() + hoop.height() * 0.3)


def compute_shot_velocity(
    start: Pos2D, target: Pos2D, *, add_variance: bool = True
) -> tuple[float, float]:
    """
    Solves ballistic launch velocity `(vx, vy)` matching the engine's per-tick
    gravity (`0.8`) and horizontal air damping (`0.985`) so the ball arcs upward
    and descends cleanly through the target hoop's `hoop` hitbox.
    """
    aim_y: float = target.y - 16.0
    dx: float = target.x - start.x
    dy: float = aim_y - start.y
    t: float = max(30.0, min(58.0, abs(dx) / 10.5 + 22.0))

    d: float = AIR_DAMPING
    denom: float = 1.0 - (d ** t)
    vx: float = dx * (1.0 - d) / denom if abs(denom) > 1e-6 else dx / t
    vy: float = (dy - 0.5 * GRAVITY * t * (t + 1.0)) / t

    if add_variance:
        vx *= random.uniform(0.96, 1.04)
        vy *= random.uniform(0.97, 1.02)

    vx = max(-36.0, min(36.0, vx))
    vy = max(-48.0, min(-12.0, vy))
    return vx, vy
