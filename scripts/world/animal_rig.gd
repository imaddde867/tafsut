class_name AnimalRig
extends RefCounted
## Moves the bones of a four-legged animal. The feet are put down on the ground and stay exactly there
## until the leg steps again, so nothing slides; hips, knees and hocks follow from where the feet are.
## The owner moves its node as it likes and then calls `step`, `bend` for neck, tail and so on, and `apply`.

class Leg:
	var bones: PackedInt32Array       ## Upper, lower, cannon, foot.
	var joints: PackedVector3Array    ## Where these begin at rest.
	var sole := Vector3.ZERO          ## The point under the foot, at rest.
	var front := false
	var foot := Vector3.ZERO          ## Where the foot is now, in the world.
	var from := Vector3.ZERO
	var swing := -1.0                 ## 0 to 1 while the foot is in the air, -1 on the ground.
	var before := 0.0                 ## Its place in the round of steps, a frame ago.
	var offset := 0.0

## Order of the feet: left hind, left fore, right hind, right fore.
const FEET: Array[String] = ["BL", "FL", "BR", "FR"]
const WALK: Array[float] = [0.0, 0.25, 0.5, 0.75]
const TROT: Array[float] = [0.0, 0.5, 0.5, 1.0]
const RUN: Array[float] = [0.0, 0.42, 0.14, 0.56]

var stride := Vector2(0.64, 1.7)     ## Length of a full round of steps, slow and fast.
var fast := 5.0                      ## Speed that goes with the long stride.
var trot_at := 1.6                   ## Above this speed the legs step in diagonal pairs,
var run_at := 4.4                    ## and above this one front and hind legs work in pairs.
var lift := 0.09
var fold := 1.0                      ## How much the lower legs fold while they swing.
var bob := 0.02
var ground: Callable                 ## (x, z) -> height
var phase := 0.0
var down := 0.0                      ## Lowers the front of the body, for grazing.

var _node: Node3D
var _skeleton: Skeleton3D
var _legs: Array[Leg] = []
var _rest: Array[Transform3D] = []
var _parent: PackedInt32Array
var _wanted: Dictionary[int, Quaternion] = {}
var _turned: Array[Quaternion] = []
var _at: PackedVector3Array
var _sag := 0.0
var _slope := 0.0
var _ready := false
var _fold := 1.0


func _init(node: Node3D, model: Node3D) -> void:
	_node = node
	_skeleton = model.find_children("*", "Skeleton3D", true, false)[0] as Skeleton3D
	for b in _skeleton.get_bone_count():
		_rest.append(_skeleton.get_bone_global_rest(b))
		_parent.append(_skeleton.get_bone_parent(b))
		_turned.append(Quaternion.IDENTITY)
		_at.append(_rest[b].origin)
	for i in 4:
		var leg := Leg.new()
		for part: String in ["Upper", "Lower", "Cannon", "Foot"]:
			var b := _skeleton.find_bone(part + FEET[i])
			leg.bones.append(b)
			leg.joints.append(_rest[b].origin)
		leg.sole = Vector3(leg.joints[3].x, 0.0, leg.joints[3].z)
		leg.front = FEET[i][0] == "F"
		leg.offset = WALK[i]
		_legs.append(leg)


func has(bone: String) -> bool:
	return _skeleton.find_bone(bone) >= 0


## Turns a bone from its rest, as seen from the animal: x nods (up is plus), y looks to the side, z tilts.
func bend(bone: String, x: float, y := 0.0, z := 0.0) -> void:
	_wanted[_skeleton.find_bone(bone)] = Quaternion.from_euler(Vector3(x, y, z))


## Moves the feet for this frame. `velocity` is that of the node, in the world.
func step(delta: float, velocity: Vector3) -> void:
	var size := _node.global_basis.x.length()
	velocity.y = 0.0
	var speed := velocity.length() / size
	if not _ready:
		_ready = true
		for leg in _legs:
			leg.foot = _on_ground(_node.to_global(leg.sole))
	var moving := speed > 0.12
	_fold = fold * lerpf(0.65, 1.0, clampf(speed / fast * 1.5, 0.0, 1.0))
	var length := lerpf(stride.x, stride.y, clampf(speed / fast, 0.0, 1.0))
	var rate := maxf(speed / length, 0.7)
	var duty := remap(clampf(speed, 0.0, run_at), 0.0, run_at, 0.68, 0.40)
	var gait := RUN if speed > run_at else (TROT if speed > trot_at else WALK)
	if moving:
		phase += rate * delta
	var in_air := 0
	for leg in _legs:
		in_air += int(leg.swing >= 0.0)
	for i in 4:
		var leg := _legs[i]
		leg.offset = move_toward(leg.offset, gait[i], delta * 1.5)
		var home := _node.to_global(leg.sole)
		var place := fposmod(phase - leg.offset, 1.0)
		if leg.swing < 0.0:
			var away := Vector2(home.x - leg.foot.x, home.z - leg.foot.z).length() / size
			var reach := leg.joints[0].y
			if away > reach * 1.6:        # put down somewhere else in one go
				leg.foot = _on_ground(home)
			elif moving and (leg.before - place > 0.5 or (place < (1.0 - duty) * 0.5 and away > length * 0.3)):
				leg.swing = 0.0
				leg.from = leg.foot
			elif not moving and away > reach * 0.09 and in_air == 0:
				leg.swing = 0.0
				leg.from = leg.foot
				in_air += 1
		leg.before = place
		if leg.swing >= 0.0:
			var pace := rate / (1.0 - duty) if moving else 2.6
			leg.swing += pace * delta
			var left := maxf(1.0 - leg.swing, 0.0) / pace
			var to := _on_ground(home + velocity * (left + (duty / rate * 0.5 if moving else 0.0)))
			if leg.swing >= 1.0:
				leg.foot = to
				leg.swing = -1.0
			else:
				var t := leg.swing
				var up := sin(PI * pow(t, 0.8)) * lift * size * (1.0 if moving else 0.6)
				leg.foot = leg.from.lerp(to, t * t * (3.0 - 2.0 * t)) + Vector3.UP * up
	# The body rides on its feet: level with them, and tilted with the slope.
	var front := 0.0
	var back := 0.0
	for leg in _legs:
		var h := (_node.to_local(leg.foot)).y - (sin(PI * pow(maxf(leg.swing, 0.0), 0.8)) * lift if leg.swing >= 0.0 else 0.0)
		if leg.front:
			front += h * 0.5
		else:
			back += h * 0.5
	var span := absf(_legs[1].sole.z - _legs[0].sole.z)
	var ease := 1.0 - exp(-9.0 * delta)
	_sag = lerpf(_sag, clampf((front + back) * 0.5, -0.4, 0.4), ease)
	_slope = lerpf(_slope, clampf(atan2(front - back, span), -0.6, 0.6), ease)


## Writes everything to the bones.
func apply() -> void:
	var speed_bob := 0.0
	for leg in _legs:
		if leg.swing >= 0.0:
			speed_bob += sin(PI * leg.swing)
	var hips := _skeleton.find_bone("Hips")
	var tilt := Quaternion(Vector3.RIGHT, _slope - down * 0.13)
	for b in _rest.size():
		var p := _parent[b]
		var q: Quaternion = _wanted.get(b, Quaternion.IDENTITY)
		if b == hips:
			q = tilt * q
			_turned[b] = q
			_at[b] = _rest[b].origin + Vector3(0, _sag + (speed_bob - 0.8) * bob - down * 0.012, 0)
			_skeleton.set_bone_pose_position(b, _at[b])
		else:
			if p < 0:
				continue
			_turned[b] = _turned[p] * q
			_at[b] = _at[p] + _turned[p] * (_rest[b].origin - _rest[p].origin)
		_set_turn(b, q)
	var to_skeleton := _skeleton.global_transform.affine_inverse()
	for leg in _legs:
		_place(leg, to_skeleton * leg.foot)


## Two joints are solved so that the foot arrives; the lower leg and foot take a pose that fits the step.
func _place(leg: Leg, sole: Vector3) -> void:
	var j := leg.joints
	var root := _at[leg.bones[0]]
	var lean := atan2((sole.x - root.x) - (leg.sole.x - j[0].x), maxf(root.y - sole.y, 0.05))
	var roll := Quaternion(Vector3.BACK, lean)
	sole = root + roll.inverse() * (sole - root)
	var behind := clampf((sole.z - root.z - (leg.sole.z - j[0].z)) / j[0].y, -0.8, 0.8)
	var cannon := -behind * (0.75 if leg.front else 0.9)
	var foot := 0.0
	if leg.swing >= 0.0:
		var s := sin(PI * leg.swing)
		var early := sin(PI * pow(leg.swing, 0.7))
		cannon += -(1.15 if leg.front else 0.55) * early * _fold
		foot = -(1.3 if leg.front else 0.9) * early * _fold + 0.25 * s * leg.swing
	else:
		foot = minf(0.0, -(behind - 0.22) * 1.6)     # the heel comes up before the foot leaves
	var ankle := sole + _nod(j[3] - leg.sole, foot)
	var knee := ankle + _nod(j[2] - j[3], cannon)
	var a := j[1] - j[0]
	var b := j[2] - j[1]
	var c := j[2] - j[0]
	var one := Vector2(a.y, a.z).length()
	var two := Vector2(b.y, b.z).length()
	var to := knee - root
	var far := clampf(Vector2(to.y, to.z).length(), absf(one - two) + 0.004, (one + two) * 0.998)
	var way := signf(wrapf(_angle(a) - _angle(c), -PI, PI))
	var open := acos(clampf((one * one + far * far - two * two) / (2.0 * one * far), -1.0, 1.0))
	var first := _angle(to) + way * open
	var elbow := Vector2(cos(first), sin(first)) * one
	var target := Vector2(cos(_angle(to)), sin(_angle(to))) * far
	var second := (target - elbow).angle()
	var turns: Array[float] = [first - _angle(a), second - _angle(b), cannon, foot]
	var last := _turned[_parent[leg.bones[0]]]
	for i in 4:
		var t := roll * Quaternion(Vector3.RIGHT, wrapf(turns[i], -PI, PI))
		_set_turn(leg.bones[i], last.inverse() * t)
		last = t


func _set_turn(b: int, q: Quaternion) -> void:
	var p := _parent[b]
	var own := _rest[b].basis.get_rotation_quaternion()
	if p >= 0:
		own = _rest[p].basis.get_rotation_quaternion().inverse() * q * own
	else:
		own = q * own
	_skeleton.set_bone_pose_rotation(b, own)


static func _angle(v: Vector3) -> float:
	return atan2(v.z, v.y)


static func _nod(v: Vector3, by: float) -> Vector3:
	return Vector3(v.x, v.y * cos(by) - v.z * sin(by), v.y * sin(by) + v.z * cos(by))


func _on_ground(p: Vector3) -> Vector3:
	p.y = ground.call(p.x, p.z) if ground.is_valid() else _node.global_position.y
	return p
