extends BodyRig
## The Brute's body. Reads its state and copies the orange and red warning glow; see BodyRig.

var _brute: Brute
var _swing := {}   ## Cloth bone -> how far it swings now (forward, sideways) and how fast.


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


## The cloth on his belt hangs straight down, trails behind him and is pushed aside by his thighs.
func _pose_more(delta: float) -> void:
	if not _rest.has("ClothF"):
		return
	var hips: Transform3D = _parts["Hips"].transform
	var to_rest := (_rest["Hips"] as Transform3D).affine_inverse()
	var turn := Basis(Vector3.UP, hips.basis.get_euler().y)
	var ahead := {}
	var aside := {}
	for side: String in ["L", "R"]:
		var down: Vector3 = turn.inverse() * -(_parts["Thigh" + side] as Node3D).basis.y
		ahead[side] = atan2(-down.z, maxf(-down.y, 0.05))
		aside[side] = atan2(down.x, maxf(-down.y, 0.05))
	var trail := clampf(_move.z * 0.09, -0.5, 0.35)
	var sway := clampf(-_move.x * 0.06, -0.3, 0.3)
	var most := maxf(ahead.L, ahead.R)
	var least := minf(ahead.L, ahead.R)
	var wants := {
		"ClothF": Vector2(maxf(trail * 0.5, most * 0.8 + 0.03), sway),
		"ClothB": Vector2(minf(trail * 1.1, least * 0.8), sway),
		"ClothL": Vector2(lerpf(trail, ahead.L, 0.55), minf(aside.L * 0.7, sway)),
		"ClothR": Vector2(lerpf(trail, ahead.R, 0.55), maxf(aside.R * 0.7, sway)),
	}
	for bone: String in wants:
		var s: Vector4 = _swing.get(bone, Vector4.ZERO)
		var at := Vector2(s.x, s.y)
		var pace := Vector2(s.z, s.w)
		var step := minf(delta, 0.033)
		pace += ((wants[bone] - at) * 150.0 - pace * 15.0) * step
		at += pace * step
		_swing[bone] = Vector4(at.x, at.y, pace.x, pace.y)
		var rest: Transform3D = to_rest * (_rest[bone] as Transform3D)
		var hang := turn * Basis(Vector3.BACK, at.y) * Basis(Vector3.RIGHT, at.x)
		var root := hips * rest.origin
		_place(bone, root, hang)
		if _rest.has(bone + "2"):   # the lower half hangs back down, and lags a little
			var link := (_rest[bone + "2"] as Transform3D).origin - (_rest[bone] as Transform3D).origin
			_place(bone + "2", root + hang * link, turn * Basis(Vector3.BACK, at.y) * Basis(Vector3.RIGHT, at.x * 0.45 - pace.x * 0.07))


func _show_signals() -> void:
	super()
	var skin := _brute._skin
	_material.set_shader_parameter("warn_color", skin.emission)
	_material.set_shader_parameter("warn", skin.emission_energy_multiplier if skin.emission_enabled else 0.0)


func _warns() -> bool:
	return _brute._skin.emission_enabled
