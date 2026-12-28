def new_world():
    return {"defeated_enemies": {}, "visited_areas": [], "current_battle": {}}


def update_world_state(world_state, area, enemy_name):
    """Record a defeated enemy for the area."""
    world_state.setdefault("defeated_enemies", {}).setdefault(area, []).append(enemy_name)
    visited = world_state.setdefault("visited_areas", [])
    if area not in visited:
        visited.append(area)
