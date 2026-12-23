extends BodyRig
## The player's body. Reads the Hero's state; see BodyRig.

var _hero: Hero


func _find_weapon_pivot() -> Node3D:
	_hero = fighter as Hero
	return visual.get_node("WeaponPivot")


func _read_state(delta: float) -> void:
	var g := goal
	for k: String in g:
		g[k] = 0.0
	g.lean = 0.04
	g.twist_gain = 0.15
	g.lean_gain = 0.05
	fall = move_toward(fall, 1.0 if _hero.state == Hero.State.DEAD else 0.0, delta * (1.7 if _hero.state == Hero.State.DEAD else 100.0))
	g.air = 0.0 if _hero.is_on_floor() or _hero.state == Hero.State.DODGE else 1.0
	g.sprint = 1.0 if _hero.is_sprinting() else 0.0
	match _hero.state:
		Hero.State.GUARD:
			g.merge({"crouch": 0.09, "stance": 0.8, "two_hands": 1.0, "lean": 0.12, "twist_gain": -0.12}, true)
		Hero.State.ATTACK:
			g.merge({"crouch": 0.08, "stance": 1.0, "lean": 0.14, "twist_gain": 0.5, "lean_gain": 0.3, "push": 0.22}, true)
			if _hero._combo_index == 2:
				g.two_hands = 1.0
		Hero.State.FATAL:
			g.merge({"crouch": 0.14, "stance": 1.2, "lean": 0.18, "lean_gain": 0.45, "push": 0.3, "two_hands": 1.0}, true)
		Hero.State.DODGE:
			if absf(visual.rotation.x) > 0.02:
				g.tuck = 1.0 if _hero._dodge_t < _hero.dodge_time * 0.72 else 0.0
			else:
				g.merge({"crouch": 0.16, "lean": 0.3, "stance": 0.7}, true)  # backstep
		Hero.State.STUN:
			g.merge({"crouch": 0.1, "lean": -0.28, "head": 0.3, "roll": 0.16, "stance": 0.7}, true)
			if _hero._stun_broken:
				g.merge({"crouch": 0.2, "lean": -0.38, "roll": 0.3}, true)
		Hero.State.DEAD:
			g.merge({"limp": 1.0, "crouch": 0.12}, true)


func _spin() -> Basis:
	if _hero.state != Hero.State.DODGE:
		return Basis.IDENTITY
	var p := (get_parent() as Node3D).get_global_transform_interpolated().basis
	return (p.inverse() * visual.get_global_transform_interpolated().basis).orthonormalized()


## Middle of the curled-up body, and how high it rolls.
func _spin_centre() -> Vector3:
	return Vector3(0, _rest_y, 0).lerp(Vector3(0, 0.68, -0.14), now.tuck)


func _spin_centre_goes_to() -> Vector3:
	return Vector3(0, _rest_y, 0).lerp(Vector3(0, 0.6, -0.1), now.tuck)
