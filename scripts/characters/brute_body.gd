extends BodyRig
## The Brute's body. Reads its state and copies the orange and red warning glow; see BodyRig.

var _brute: Brute


func _find_weapon_pivot() -> Node3D:
	_brute = fighter as Brute
	return visual.get_node("ClubPivot")


func _read_state(delta: float) -> void:
	var g := goal
	for k: String in g:
		g[k] = 0.0
	g.merge({"lean": 0.2, "twist_gain": 0.12, "lean_gain": 0.05, "crouch": 0.05, "head": -0.1}, true)
	var dead := _brute.state == Brute.State.DEAD
	fall = move_toward(fall, 1.0 if dead else 0.0, delta * (1.15 if dead else 100.0))
	fall_forward = true
	match _brute.state:
		Brute.State.CHASE:
			g.stance = 0.3
		Brute.State.WINDUP, Brute.State.ATTACK:
			var hit := _brute._current_hit()
			var strike := _brute.state == Brute.State.ATTACK
			g.merge({"stance": 1.4, "crouch": 0.12, "lean_gain": 0.38, "twist_gain": 0.5, "lean": 0.22}, true)
			if _brute._attack.gap_closer:  # head down, horns first
				g.merge({"lean": 0.62 if strike else 0.4, "crouch": 0.16, "head": 0.1, "stance": 0.4}, true)
			elif absf(hit.raise.x) > 60.0:  # overhead: both hands
				g.merge({"two_hands": 1.0, "push": 0.5 if strike else 0.1, "crouch": 0.36 if strike else 0.02}, true)
			else:
				g.push = 0.3 if strike else 0.0
		Brute.State.RECOVER:
			g.merge({"stance": 1.0, "crouch": 0.14, "lean": 0.34, "head": -0.05}, true)
		Brute.State.GROGGY:
			g.merge({"kneel": 1.0, "crouch": 0.4, "lean": 0.55, "head": 0.45, "limp": 0.9, "roll": 0.08}, true)
		Brute.State.DOWN:
			g.merge({"limp": 0.8, "head": 0.0, "lean": -0.05}, true)
		Brute.State.DEAD:
			g.merge({"limp": 1.0, "crouch": 0.2, "head": 0.2}, true)


## Knocked onto its back after a Fatal Attack (positive tilt). The groggy slump is posed here instead.
func _spin() -> Basis:
	if visual.rotation.x <= 0.0 or fall > 0.0:
		return Basis.IDENTITY
	var p := (get_parent() as Node3D).get_global_transform_interpolated().basis
	return (p.inverse() * visual.get_global_transform_interpolated().basis).orthonormalized()


func _spin_centre_goes_to() -> Vector3:
	return Vector3(0, lerpf(_rest_y, thickness, clampf(visual.rotation.x / 1.35, 0.0, 1.0)), 0)


func _show_signals() -> void:
	super()
	var skin := _brute._skin
	_material.set_shader_parameter("warn_color", skin.emission)
	_material.set_shader_parameter("warn", skin.emission_energy_multiplier if skin.emission_enabled else 0.0)


func _warns() -> bool:
	return _brute._skin.emission_enabled
