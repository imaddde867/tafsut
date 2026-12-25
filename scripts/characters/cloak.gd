extends Node3D
## The loose parts of a skinned fighter that BodyRig does not know about: a cloak that hangs, a fist
## that closes around the hilt, and a blade that leads with its edge. Only looks; it reads the pose
## BodyRig just made and changes nothing the fight can see (the hilt and the tip stay where they are).
##
## Lives on the root of the model scene, so it runs right after the Body above it. The model carries a
## grid of bones named Cloak_<column>_<row>, columns around the body from one front edge to the other.
##
## The cloak is not simulated. Every frame its shape is worked out from scratch: it hangs from the
## shoulders in the folds it was made with, trails a little behind the movement, makes room for the legs,
## and its front edge slides back over an arm that reaches out. Nothing can pile up, so nothing can jitter.

@export var trail := 0.075             ## Meters the hem stays behind for each m/s.
@export var trail_most := 0.42
@export var breeze := 0.018            ## How far the hem stirs when standing still, meters.
@export var wind := Vector3(0.16, 0.0, -0.04)   ## How far a steady wind carries the hem, in the world. The grass bends the same way.
@export var folds := 0.045             ## How deep the broad folds are at the hem, meters.
@export var softness := 13.0           ## How fast the cloth follows; lower is heavier.

const GAP := 0.045                     ## Cloth to skin.
## What the cloth must stay outside of: bone, far end, radius.
const LIMBS: Array[Array] = [
	["Chest", "Head", 0.15], ["Hips", "Chest", 0.15],
	["ThighL", "ShinL", 0.12], ["ThighR", "ShinR", 0.12], ["ShinL", "FootL", 0.07], ["ShinR", "FootR", 0.07],
	["UpperArmL", "ForearmL", 0.065], ["UpperArmR", "ForearmR", 0.065], ["ForearmL", "HandL", 0.05], ["ForearmR", "HandR", 0.05],
]
const WIDEST := 0.30                   ## Arms lift the cloth no further than this; beyond, it slides back over them.

var columns := 0
var rows := 0
var _body: BodyRig
var _skeleton: Skeleton3D
var _weapon: Node3D
var _bone := PackedInt32Array()
var _limb := PackedInt32Array()        ## Bone pairs, as in LIMBS.
var _hang := PackedVector3Array()      ## Where each point hangs below the top of its column, seen from the chest.
var _top := PackedVector3Array()       ## The top of each column, seen from the chest.
var _angle := PackedFloat32Array()     ## Around the body from the front, right is positive, for each point.
var _far := PackedFloat32Array()       ## Distance from the middle of the body.
var _at := PackedVector3Array()        ## Now, in the frame that turns with the chest but stands upright.
var _back: Array[Transform3D] = []     ## From the grid's frame to the bone.
var _chest := 0
var _drag := Vector3.ZERO
var _push := Vector2.ZERO              ## How far the left and the right edge are pushed back, radians.
var _yaw := 0.0                        ## Direction the hem still faces.
var _time := 0.0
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
	for l in LIMBS:
		_limb.append(_skeleton.find_bone(l[0]))
		_limb.append(_skeleton.find_bone(l[1]))
	var chest := _skeleton.get_bone_global_rest(_chest).origin   # the rest pose stands upright, facing -z
	for c in columns:
		for r in rows:
			var bone := _skeleton.find_bone("Cloak_%d_%d" % [c, r])
			var p := _skeleton.get_bone_global_rest(bone).origin - chest
			_bone.append(bone)
			_at.append(p)
			_angle.append(atan2(p.x, -p.z))
			_far.append(Vector2(p.x, p.z).length())
			if r == 0:
				_top.append(p)
			_hang.append(p - _top[c])
	for i in _bone.size():
		var rest := _skeleton.get_bone_global_rest(_bone[i])
		_back.append(_frame(i).affine_inverse() * Transform3D(rest.basis, rest.origin - chest))


func _process(delta: float) -> void:
	if _body == null or not _body.is_visible_in_tree() or delta <= 0.0:
		_awake = false
		return
	_hold_weapon(delta)
	_drape(delta)


# --- Cloak --------------------------------------------------------------------------------

func _drape(delta: float) -> void:
	if columns == 0:
		return
	_time += delta
	var place := _body.global_transform.affine_inverse() * _skeleton.global_transform
	place = (_body.get_parent() as Node3D).get_global_transform_interpolated() * _body.transform * place
	var chest := place * _skeleton.get_bone_global_pose(_chest)
	var turned := chest.basis.orthonormalized() * _skeleton.get_bone_global_rest(_chest).basis.orthonormalized().inverse()
	var curled: float = clampf(maxf(_body.now.get("tuck", 0.0), _body.fall), 0.0, 1.0)
	var ahead := -turned.z
	var yaw := atan2(-ahead.x, -ahead.z) if Vector2(ahead.x, ahead.z).length() > 0.2 else _yaw
	var upright := Basis(Vector3.UP, yaw)
	# Rolling or lying down, the cloth goes with the body; otherwise it hangs straight down.
	var stand := Basis(upright.get_rotation_quaternion().slerp(turned.get_rotation_quaternion(), curled))
	var into := stand.inverse()
	if not _awake:
		_yaw = yaw
		_drag = Vector3.ZERO
	var late := 1.0 - exp(-7.0 * delta)
	_yaw = yaw - clampf(wrapf(yaw - _yaw, -PI, PI) * (1.0 - late), -0.5, 0.5)
	var twist := wrapf(_yaw - yaw, -PI, PI) * (1.0 - curled)
	var velocity := _body.fighter.velocity if _body.fighter else Vector3.ZERO
	var pull := into * (velocity * -trail)
	pull.y *= 0.5
	pull += into * wind * (0.85 + 0.15 * sin(_time * 0.8))
	_drag = _drag.lerp(pull.limit_length(trail_most) * (1.0 - curled), late)
	_make_room(chest.origin, place, into, delta, curled)

	# Where the limbs are, in the cloak's own frame.
	var from := PackedVector3Array()
	var to := PackedVector3Array()
	for k in LIMBS.size():
		from.append(into * ((place * _skeleton.get_bone_global_pose(_limb[k * 2])).origin - chest.origin))
		to.append(into * ((place * _skeleton.get_bone_global_pose(_limb[k * 2 + 1])).origin - chest.origin))
	var lean := into * turned
	var ground := _body.fighter.get_global_transform_interpolated().origin.y + 0.04 - chest.origin.y if _body.fighter else -INF
	var quick := 1.0 - exp(-softness * delta) if _awake else 1.0
	_awake = true
	for c in columns:
		var top := lean * _top[c]
		var above := 0.0                 # cloth that was lifted higher up does not fall in again below
		for r in rows:
			var i := c * rows + r
			if r == 0:
				_at[i] = top
				continue
			var low := float(r) / (rows - 1)
			# Around the body: the edges give way to the arms.
			var angle := _angle[i]
			var side := _push.y if angle > 0.0 else _push.x
			var edge := absf(_angle[(columns - 1 if _angle[(columns - 1) * rows + r] * angle > 0.0 else 0) * rows + r])
			var free := (PI - absf(angle)) / maxf(PI - edge, 0.1)
			angle += signf(angle) * free * side * minf(low * 2.0, 1.0) + twist * low * low
			var out := Vector3(sin(angle), 0.0, -cos(angle))
			var p := out * _far[i]
			p.y = top.y + _hang[i].y
			p += (top - _top[c]) * Vector3(1, 0, 1) * (1.0 - low * 0.5)
			# Behind the movement, but never through the body: only the lee side fills.
			var lee := clampf(0.45 + out.dot(_drag.normalized()), 0.0, 1.0) if _drag.length() > 0.001 else 0.0
			var swing := _drag * low * sqrt(low) * lee
			p += swing
			p.y += swing.length() * 0.35 * low
			# Broad folds that run down at a slant, unevenly.
			p += out * (sin(angle * 4.0 + 0.8 - low * 1.1) + 0.55 * sin(angle * 7.0 + 2.0 + low * 0.7)) * folds * low
			p += out * sin(_time * 1.5 + c * 0.9 + low * 1.5) * breeze * low * (1.0 + _drag.length() * 3.0)
			# Room for the limbs.
			var need := 0.0
			for k in from.size():
				var a := from[k]
				var b := to[k]
				var t := clampf((p.y - a.y) / (b.y - a.y), 0.0, 1.0) if absf(b.y - a.y) > 0.02 else 0.0
				var q := a.lerp(b, t)
				var off := absf(p.y - q.y)
				if off < 0.2:
					var reach := q.x * out.x + q.z * out.z + float(LIMBS[k][2]) + GAP
					need = maxf(need, minf(reach, WIDEST + 0.12 * low) * (1.0 - off * 3.0))
			need = maxf(need, above * 0.99)
			above = need
			var has := p.x * out.x + p.z * out.z
			if need > has:
				p += out * (need - has)
			_at[i] = _at[i].lerp(p, quick)
			_at[i].y = maxf(_at[i].y, ground)
	var pose_chest := (place * _skeleton.get_bone_global_pose(_chest)).affine_inverse() * Transform3D(stand, chest.origin)
	for i in _bone.size():
		var pose := pose_chest * _frame(i) * _back[i]
		_skeleton.set_bone_pose_position(_bone[i], pose.origin)
		_skeleton.set_bone_pose_rotation(_bone[i], pose.basis.get_rotation_quaternion())


## An arm that reaches out of the cloak on its side pushes the front edge back behind it.
func _make_room(middle: Vector3, place: Transform3D, into: Basis, delta: float, curled: float) -> void:
	var goal := Vector2.ZERO
	for s in 2:
		var side := "LR"[s]
		var elbow := into * ((place * _skeleton.get_bone_global_pose(_skeleton.find_bone("Forearm" + side))).origin - middle)
		var hand := into * ((place * _skeleton.get_bone_global_pose(_skeleton.find_bone("Hand" + side))).origin - middle)
		for t: float in [0.35, 0.7, 1.0]:
			var p := elbow.lerp(hand, t)
			var out := smoothstep(0.38, 0.5, Vector2(p.x, p.z).length())
			var angle := atan2(p.x, -p.z) * (1.0 if s == 1 else -1.0)
			if angle > -0.5:
				goal[s] = maxf(goal[s], out * clampf(angle + 0.35 - 0.37, 0.0, 1.9))
	goal *= 1.0 - curled
	for s in 2:
		_push[s] = lerpf(_push[s], goal[s], 1.0 - exp(-(14.0 if goal[s] > _push[s] else 4.0) * delta))


## The grid's own frame at a point: across, down and out of the cloth.
func _frame(i: int) -> Transform3D:
	var r := i % rows
	var down := _at[i + (1 if r < rows - 1 else 0)] - _at[i - (1 if r > 0 else 0)]
	var across := _at[i + (rows if i + rows < _at.size() else 0)] - _at[i - (rows if i >= rows else 0)]
	var y := -down.normalized()
	var z := across.cross(y).normalized()
	return Transform3D(Basis(y.cross(z), y, z), _at[i])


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
