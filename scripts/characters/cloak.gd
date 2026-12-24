extends Node3D
## The loose parts of a skinned fighter that BodyRig does not know about: a cloak that swings, a fist
## that closes around the hilt, and a blade that leads with its edge. Only looks; it reads the pose
## BodyRig just made and changes nothing the fight can see (the hilt and the tip stay where they are).
##
## Lives on the root of the model scene, so it runs right after the Body above it. The model carries a
## grid of bones named Cloak_<column>_<row>, columns from the front edge on the right around the back to
## the one on the left. Each frame they move as a small cloth: pulled down, held back by the air, kept
## off the limbs, and always a little inclined to fall back into the folds they were made with.

@export var air := 1.55                ## How strongly the air holds the cloak back when running.
@export var wind := Vector3(0.75, 0.0, -0.3)  ## Breeze, m/s. The same direction the grass bends.
@export var settle := Vector2(16.0, 1.3) ## How strongly it keeps its folds, at the shoulders and at the hem.
@export var steps_per_second := 90.0

## Limbs the cloth must stay outside of: bone, far end, radius, first and last row it matters for, side.
const LIMBS: Array[Array] = [
	["Chest", "Head", 0.17, 0, 4, 0], ["Hips", "Chest", 0.135, 1, 6, 0],
	["ThighL", "ShinL", 0.085, 2, 6, 0], ["ThighR", "ShinR", 0.085, 2, 6, 0],
	["ShinL", "FootL", 0.06, 3, 6, 0], ["ShinR", "FootR", 0.06, 3, 6, 0],
	["UpperArmL", "ForearmL", 0.055, 0, 3, -1], ["UpperArmR", "ForearmR", 0.055, 0, 3, 1],
	["ForearmL", "HandL", 0.05, 1, 5, -1], ["ForearmR", "HandR", 0.05, 1, 5, 1],
]
const GAP := 0.035                     ## Cloth to skin.

var columns := 0
var rows := 0
var _body: BodyRig
var _skeleton: Skeleton3D
var _weapon: Node3D
var _bone := PackedInt32Array()
var _at := PackedVector3Array()        ## In the world.
var _before := PackedVector3Array()
var _home := PackedVector3Array()      ## Where each point hangs, seen from the chest.
var _arm_home := PackedVector3Array()  ## The same for the top row seen from the upper arm it lies on.
var _arm := PackedFloat32Array()       ## How much a top point rides on that arm.
var _back: Array[Transform3D] = []     ## From the grid's frame to the bone.
var _down := PackedFloat32Array()      ## Distance to the point below.
var _across := PackedFloat32Array()    ## Distance to the next column.
var _limbs: Array[Dictionary] = []
var _chest := 0
var _time := 0.0
var _left_over := 0.0
var _awake := false
var _tip := Vector3.ZERO
var _roll := 0.0


func _ready() -> void:
	_body = get_parent() as BodyRig
	_skeleton = find_children("*", "Skeleton3D", true, false)[0] as Skeleton3D
	_weapon = find_child("Weapon", true, false) as Node3D
	_chest = _skeleton.find_bone("Chest")
	while _skeleton.find_bone("Cloak_%d_0" % columns) >= 0:
		columns += 1
	while _skeleton.find_bone("Cloak_0_%d" % rows) >= 0:
		rows += 1
	var rest := PackedVector3Array()
	for c in columns:
		for r in rows:
			_bone.append(_skeleton.find_bone("Cloak_%d_%d" % [c, r]))
			rest.append(_skeleton.get_bone_global_rest(_bone[-1]).origin)
	var chest := _skeleton.get_bone_global_rest(_chest)
	_at = rest.duplicate()
	for i in rest.size():
		_home.append(chest.affine_inverse() * rest[i])
		_down.append(rest[i].distance_to(rest[i + 1]) if i % rows < rows - 1 else 0.0)
		_across.append(rest[i].distance_to(rest[i + rows]) if i + rows < rest.size() else 0.0)
		_back.append(_frame(i).affine_inverse() * _skeleton.get_bone_global_rest(_bone[i]))
	for c in columns:
		var p := rest[c * rows]
		var upper := _skeleton.get_bone_global_rest(_skeleton.find_bone("UpperArmL" if p.x < 0.0 else "UpperArmR"))
		_arm_home.append(upper.affine_inverse() * p)
		_arm.append(0.3 * smoothstep(0.10, 0.20, absf(p.x)))
	for l in LIMBS:
		var a := _skeleton.find_bone(l[0])
		var b := _skeleton.find_bone(l[1])
		var from := _skeleton.get_bone_global_rest(a).origin
		var to := _skeleton.get_bone_global_rest(b).origin
		var near := PackedFloat32Array()
		for i in rest.size():
			# Where the cloth was made to lie closer than that, it may.
			near.append(minf(l[2] + GAP, _to_line(rest[i], from, to).length() * 0.97))
		var points := PackedInt32Array()
		for i in rest.size():
			var row := i % rows
			var side := signf(rest[i].x)
			if row >= maxi(l[3], 1) and row <= l[4] and (l[5] == 0 or side == l[5]):
				points.append(i)
		_limbs.append({"a": a, "b": b, "near": near, "points": points})


func _process(delta: float) -> void:
	if _body == null or not _body.is_visible_in_tree() or delta <= 0.0:
		_awake = false
		return
	_hold_weapon(delta)
	_swing(delta)


# --- Cloak --------------------------------------------------------------------------------

func _swing(delta: float) -> void:
	if columns == 0:
		return
	var place := _skeleton.global_transform
	var chest := place * _skeleton.get_bone_global_pose(_chest)
	var homes := PackedVector3Array()
	for h in _home:
		homes.append(chest * h)
	var arms := [place * _skeleton.get_bone_global_pose(_skeleton.find_bone("UpperArmL")), place * _skeleton.get_bone_global_pose(_skeleton.find_bone("UpperArmR"))]
	for c in columns:
		var i := c * rows
		homes[i] = homes[i].lerp((arms[0] if _home[i].x < 0.0 else arms[1]) * _arm_home[c], _arm[c])
	if not _awake or _at[0].distance_squared_to(homes[0]) > 4.0:   # shown again, or carried far away
		_at = homes.duplicate()
		_before = homes.duplicate()
		_awake = true
	var ends: Array[Vector3] = []
	for l in _limbs:
		ends.append((place * _skeleton.get_bone_global_pose(l.a)).origin)
		ends.append((place * _skeleton.get_bone_global_pose(l.b)).origin)
	var elbows := PackedVector3Array()
	for bone: String in ["ForearmL", "ForearmR", "HandL", "HandR"]:
		elbows.append((place * _skeleton.get_bone_global_pose(_skeleton.find_bone(bone))).origin)
	var ground := _body.fighter.global_position.y + 0.03 if _body.fighter else -INF
	var tuck: float = _body.now.get("tuck", 0.0)
	_left_over = minf(_left_over + delta, 0.05)
	var step := 1.0 / steps_per_second
	while _left_over >= step:
		_left_over -= step
		_step(step, homes, ends, elbows, chest, ground, tuck)
	var inverse := (place * _skeleton.get_bone_global_pose(_chest)).affine_inverse()
	for i in _bone.size():
		var pose := inverse * _frame(i) * _back[i]
		_skeleton.set_bone_pose_position(_bone[i], pose.origin)
		_skeleton.set_bone_pose_rotation(_bone[i], pose.basis.get_rotation_quaternion())


func _step(dt: float, homes: PackedVector3Array, ends: Array[Vector3], elbows: PackedVector3Array, chest: Transform3D,
		ground: float, tuck: float) -> void:
	_time += dt
	var breeze := wind * (1.0 + 0.6 * sin(_time * 1.7) + 0.35 * sin(_time * 2.9 + 1.0))
	for c in columns:
		var gust := breeze * (1.0 + 0.4 * sin(_time * 2.3 + c * 0.8))
		for r in rows:
			var i := c * rows + r
			var p := _at[i]
			if r == 0:
				_before[i] = p
				# Slide there over the steps of this frame instead of jumping.
				_at[i] = p.lerp(homes[i], 0.6)
				continue
			var speed := (p - _before[i]) / dt
			var pull := Vector3(0.0, -9.8, 0.0) + (gust - speed) * air
			_before[i] = p
			p += speed * dt * 0.995 + pull * dt * dt
			var keep := lerpf(settle.x, settle.y, sqrt(float(r) / (rows - 1)))
			keep = lerpf(keep, 26.0, tuck)
			_at[i] = p.lerp(homes[i], 1.0 - exp(-keep * dt))
	for pass_ in 3:
		for i in _at.size():
			var r := i % rows
			if r < rows - 1:
				var d := _at[i + 1] - _at[i]
				var l := d.length()
				var fix := d * ((l - _down[i]) / maxf(l, 0.001))
				if r == 0:
					_at[i + 1] -= fix
				else:
					_at[i] += fix * 0.5
					_at[i + 1] -= fix * 0.5
			if r > 0 and i + rows < _at.size():
				var d := _at[i + rows] - _at[i]
				var l := d.length()
				var off := l - _across[i]
				if off < 0.0:
					off *= 0.35   # wool gathers easily, but does not stretch
				var fix := d * (off * 0.5 / maxf(l, 0.001))
				_at[i] += fix
				_at[i + rows] -= fix
		if pass_ != 1:
			for k in _limbs.size():
				var a := ends[k * 2]
				var b := ends[k * 2 + 1]
				var near: PackedFloat32Array = _limbs[k].near
				for i: int in _limbs[k].points:
					var out := _to_line(_at[i], a, b)
					var l := out.length()
					if l < near[i] and l > 0.0001:
						_at[i] += out * ((near[i] - l) / l)
	if tuck < 0.5:
		_over_elbows(elbows, chest)
	for i in _at.size():
		if _at[i].y < ground:
			_at[i].y = ground


## Elbows and fists fit between the points of the grid, so near one the whole cloth is carried outward.
func _over_elbows(elbows: PackedVector3Array, chest: Transform3D) -> void:
	var spine := chest.basis.y.normalized()
	var front := -chest.basis.z.normalized()
	for e in elbows:
		var arm := e - chest.origin
		var high := arm.dot(spine)
		arm -= spine * high
		var far := arm.length()
		if far < 0.08:
			continue
		arm /= far
		if arm.dot(front) > 0.75:   # out through the opening
			continue
		for i in _at.size():
			if i % rows == 0:
				continue
			var p := _at[i] - chest.origin
			var h := p.dot(spine)
			p -= spine * h
			var l := p.length()
			if l < 0.01:
				continue
			var near := smoothstep(0.45, 0.94, p.dot(arm) / l) * (1.0 - smoothstep(0.10, 0.34, absf(h - high)))
			if near > 0.0:
				_at[i] += p / l * maxf(0.0, far * p.dot(arm) / l + 0.09 - l) * near


## The grid's own frame at a point: across, down and out of the cloth.
func _frame(i: int) -> Transform3D:
	var r := i % rows
	var down := _at[i + (1 if r < rows - 1 else 0)] - _at[i - (1 if r > 0 else 0)]
	var across := _at[i + (rows if i + rows < _at.size() else 0)] - _at[i - (rows if i >= rows else 0)]
	var y := -down.normalized()
	var z := across.cross(y).normalized()
	return Transform3D(Basis(y.cross(z), y, z), _at[i])


func _to_line(p: Vector3, a: Vector3, b: Vector3) -> Vector3:
	var d := b - a
	return p - (a + d * clampf((p - a).dot(d) / maxf(d.length_squared(), 0.0001), 0.0, 1.0))


# --- Hands and sword ----------------------------------------------------------------------

func _hold_weapon(delta: float) -> void:
	if _weapon == null:
		return
	# The edge leads: roll the blade so it cuts the way it moves.
	var tip := _weapon.global_transform * Vector3(0, 0, -0.8)
	var move := _weapon.global_basis.orthonormalized().inverse() * (tip - _tip) / delta
	_tip = tip
	var goal := 0.0
	if Vector2(move.x, move.y).length() > 5.0:
		goal = wrapf(atan2(-move.x, move.y), -PI * 0.5, PI * 0.5)
	_roll = lerp_angle(_roll, goal, 1.0 - exp((-40.0 if goal != 0.0 else -7.0) * delta))
	_weapon.basis = _weapon.basis * Basis(Vector3.BACK, _roll)
	var limp: float = _body.now.limp
	_grip("R", 0.0, 1.0 - limp * 0.6)
	_grip("L", _body.left_hand_at, _body.now.two_hands * (1.0 - limp))


## Closes a hand around the hilt: the fist lines up with the blade, and the wrist gives way for it.
func _grip(side: String, along: float, how_much: float) -> void:
	var hand := _skeleton.find_bone("Hand" + side)
	if how_much < 0.02:
		_skeleton.reset_bone_pose(hand)
		return
	var fore := _skeleton.find_bone("Forearm" + side)
	var rest := _skeleton.get_bone_global_rest(hand)
	var thumb := _skeleton.get_bone_global_rest(_skeleton.find_bone("Thumb" + side)).origin
	var knuckles := _skeleton.get_bone_global_rest(_skeleton.find_bone("Fingers" + side)).origin
	var length := (knuckles - rest.origin).normalized()
	var axis := thumb - rest.origin
	axis = (axis - length * axis.dot(length)).normalized()   # from the little finger to the thumb: the blade comes out here
	var held := _skeleton.global_transform.affine_inverse() * _weapon.global_transform
	var blade := -held.basis.z.normalized()
	var arm := _skeleton.get_bone_global_pose(fore)
	var natural := (arm * _skeleton.get_bone_rest(hand)).basis.orthonormalized()
	var to_rest := rest.basis.orthonormalized().inverse()
	var now_axis := natural * (to_rest * axis)
	var turn := Quaternion(now_axis, blade)
	var limit := 2.1
	if turn.get_angle() > limit:
		turn = Quaternion(turn.get_axis(), limit)
	turn = Quaternion.IDENTITY.slerp(turn, how_much)
	var basis_now := Basis(turn) * natural
	# The middle of the fist, not the wrist, sits on the hilt.
	var palm := to_rest * (_skeleton.get_bone_global_rest(_skeleton.find_bone("Palm" + side)).origin - rest.origin)
	var hilt := held.origin + blade * along
	var wrist := hilt - basis_now * palm
	var elbow := arm.origin
	var straight := (_skeleton.get_bone_rest(hand).origin).length()
	wrist = (arm * _skeleton.get_bone_rest(hand).origin).lerp(wrist, how_much)
	wrist = elbow + (wrist - elbow).normalized() * clampf(elbow.distance_to(wrist), straight * 0.9, straight * 1.12)
	var swing := Quaternion((arm * _skeleton.get_bone_rest(hand).origin - elbow).normalized(), (wrist - elbow).normalized())
	var arm_now := Transform3D(Basis(swing) * arm.basis, elbow)
	_skeleton.set_bone_global_pose(fore, arm_now)
	_skeleton.set_bone_global_pose(hand, Transform3D(basis_now, wrist))
