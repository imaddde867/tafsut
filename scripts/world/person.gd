extends Node3D
## Keeps a person of the valley alive: breathing, shifting weight over planted feet, looking around,
## blinking, and the work of their hands. It bends the bones of the model in the pose it was built in,
## so nothing here needs animation files. Sits on the root of scenes/world/people/*.tscn.

enum Style {STAND, SIT, GRIND, MEND, CHILD}
## What a hand does while the body sways: hangs free, stays where it is, or stays on the hip.
enum Hold {FREE, STILL, HIP}

@export var style := Style.STAND
@export var left_hand := Hold.FREE
@export var right_hand := Hold.FREE
@export var notice := 4.6              ## Looks at the hero from this close, in meters.
@export var gaze := Vector2(0.0, -4.0) ## Where the eyes rest, degrees to the left and up.
@export var wander := 1.0              ## How much they look around.
@export var far_away := 45.0           ## Beyond this they hold still.

const STROKE := 0.13                   ## Half the way the rubbing stone travels.

## The grinder's stroke, -1 pulled back to 1 pushed out. The rubbing stone follows it.
var push := 0.0
## How fast the whole person is being turned, in radians per second: they take small steps instead of sliding.
var turning := 0.0

var _skeleton: Skeleton3D
var _faces: Array[MeshInstance3D] = []
var _id := {}
var _parent := PackedInt32Array()
var _local: Array[Transform3D] = []    ## Each bone against its parent, in the built pose.
var _rest: Array[Transform3D] = []     ## Each bone in the model, in the built pose.
var _now: Array[Transform3D] = []
var _turn := {}                        ## Bone -> extra turn this frame, in the model's axes.
var _hero: Node3D
var _t := randf() * 100.0
var _blink_in := randf_range(0.5, 4.0)
var _blink := 0.0
var _glance := Vector2.ZERO
var _glance_in := 0.0
var _head := Vector2.ZERO
var _eyes := Vector2.ZERO
var _seen := 0.0                       ## 0 minding their own business, 1 looking at the hero.
var _step := 0.0
var _steps := 0.0
var _skip := 0
var _tick := randi() % 4


func _ready() -> void:
	_skeleton = find_children("*", "Skeleton3D", true, false)[0] as Skeleton3D
	for i in _skeleton.get_bone_count():
		_id[_skeleton.get_bone_name(i)] = i
		_parent.append(_skeleton.get_bone_parent(i))
		_local.append(_skeleton.get_bone_rest(i))
		_rest.append(_skeleton.get_bone_global_rest(i))
	_now = _rest.duplicate()
	for n in find_children("*", "MeshInstance3D", true, false):
		var piece := n as MeshInstance3D
		if piece.find_blend_shape_by_name("blink") >= 0:
			_faces.append(piece)
	_hero = get_tree().get_first_node_in_group("player") as Node3D


func _process(delta: float) -> void:
	_t += delta
	push = sin(_t * 2.6)
	var camera := get_viewport().get_camera_3d()
	if camera:
		var away := camera.global_position.distance_to(global_position)
		_tick += 1
		_skip += 1
		if away > far_away or (away > 14.0 and _tick % 2 == 1) or (away > 4.0 and camera.is_position_behind(global_position + Vector3.UP)):
			return
	delta *= _skip if _skip > 0 else 1
	delta = minf(delta, 0.1)
	_skip = 0
	_look(delta)
	_blinks(delta)
	_turn.clear()
	_steps = move_toward(_steps, 1.0 if absf(turning) > 0.25 else 0.0, delta * 4.0)
	_step += delta * 7.5 * _steps
	match style:
		Style.GRIND:
			_grind()
		Style.MEND:
			_mend()
		_:
			_idle()
	_apply_head()
	_solve()


# --- Where they look ----------------------------------------------------------------------

func _look(delta: float) -> void:
	_glance_in -= delta
	if _glance_in <= 0.0:
		var busy := style in [Style.GRIND, Style.MEND]
		_glance_in = randf_range(1.6, 5.5) * (0.6 if style == Style.CHILD else 1.0)
		var wide := (6.0 if busy else 24.0) * wander
		_glance = Vector2(randf_range(-wide, wide), randf_range(-0.35, 0.25) * wide)
		if randf() < 0.35:
			_glance = Vector2.ZERO
	var want := gaze + _glance
	var close := 0.0
	if _hero:
		var face := global_transform * _rest[_id["Head"]].origin
		var to := global_basis.orthonormalized().inverse() * (_hero.global_position + Vector3.UP * 1.55 - face)
		var flat := Vector2(to.x, to.z).length()
		var yaw := rad_to_deg(atan2(-to.x, -to.z))
		if flat < notice and absf(yaw) < 115.0:
			close = 1.0
			var at := Vector2(yaw, rad_to_deg(atan2(to.y, flat)))
			# People look away now and then, and only for a moment.
			if fposmod(_t, 7.3) > 6.6:
				at += Vector2(14.0, -9.0)
			want = want.lerp(at, smoothstep(0.0, 0.3, _seen))
	_seen = move_toward(_seen, close, delta * 1.6)
	# The eyes jump there, the head follows.
	var head_goal := Vector2(clampf(want.x * 0.78, -62.0, 62.0), clampf(want.y * 0.7, -34.0, 24.0))
	_head = _head.lerp(head_goal, 1.0 - exp(-3.6 * delta))
	var eye_goal := (want - _head).clamp(Vector2(-24.0, -16.0), Vector2(24.0, 14.0))
	_eyes = _eyes.lerp(eye_goal, 1.0 - exp(-22.0 * delta))


func _blinks(delta: float) -> void:
	_blink_in -= delta
	if _blink_in <= 0.0:
		_blink = 1.0
		_blink_in = 0.25 if randf() < 0.15 else randf_range(1.8, 5.5)
	_blink = move_toward(_blink, 0.0, delta * 6.0)
	var shut := sin(clampf(_blink, 0.0, 1.0) * PI)
	# The lids follow the eyes down.
	var lids := clampf(-_eyes.y * 0.022 - 0.05, 0.0, 0.35)
	for piece in _faces:
		piece.set_blend_shape_value(piece.find_blend_shape_by_name("blink"), clampf(maxf(shut * 1.05, lids), 0.0, 1.0))


func _apply_head() -> void:
	var drift := Vector2(sin(_t * 0.83) + 0.5 * sin(_t * 1.91), sin(_t * 0.67 + 1.0)) * 1.1
	var h := _head + drift
	_add("Chest", Vector3(0.0, h.x * 0.10, 0.0))
	_add("Neck", Vector3(h.y * 0.40, h.x * 0.36, -h.x * 0.05))
	_add("Head", Vector3(h.y * 0.60, h.x * 0.54, -h.x * 0.04))
	for eye: String in ["EyeL", "EyeR"]:
		_add(eye, Vector3(_eyes.y, _eyes.x, 0.0))


# --- What the body does -------------------------------------------------------------------

func _idle() -> void:
	var child := style == Style.CHILD
	var sit := style == Style.SIT
	var lively := 2.1 if child else (0.5 if sit else 1.0)
	var pace := 1.7 if child else 1.0
	var breath := sin(_t * (2.3 if child else 1.65))
	var shift := (sin(_t * 0.37 * pace) + 0.6 * sin(_t * 0.61 * pace + 2.0)) * lively
	var turn := (sin(_t * 0.29 * pace + 1.0) + 0.5 * sin(_t * 0.73 * pace)) * lively
	var hips := Vector3(shift * 0.007, -absf(shift) * 0.0012, sin(_t * 0.43 * pace) * 0.004 * lively)
	if child:   # up on the toes for a moment, now and then
		hips.y += 0.03 * smoothstep(0.86, 1.0, sin(_t * 0.9)) * (0.6 + 0.4 * sin(_t * 9.0))
	if sit:
		hips = Vector3.ZERO
	hips.y -= 0.012 * _steps * absf(cos(_step))
	_add("Hips", Vector3(0.0, turn * 0.8, -shift * 0.7))
	_add("Spine", Vector3(-breath * 0.35, turn * 0.5, shift * 0.7))
	_add("Chest", Vector3(breath * 0.8, turn * 0.4, shift * 0.25))
	_add("ClavL", Vector3(0.0, 0.0, -breath * 0.8))
	_add("ClavR", Vector3(0.0, 0.0, breath * 0.8))
	_add("Neck", Vector3(-breath * 0.4, 0.0, 0.0))
	for s: String in ["L", "R"]:
		var side := -1.0 if s == "L" else 1.0
		var hold: Hold = left_hand if s == "L" else right_hand
		var phase := 0.0 if s == "L" else 1.7
		var swing := sin(_t * 0.9 * pace + phase) * lively
		if hold == Hold.FREE:
			_add("UpperArm" + s, Vector3(swing * 0.9, 0.0, side * (0.4 + 0.5 * breath)))
			_add("Forearm" + s, Vector3(1.2 + swing * 1.4 + (6.0 * maxf(0.0, sin(_t * 1.9)) if child and s == "R" else 0.0), 0.0, 0.0))
			_add("Hand" + s, Vector3(swing * 1.5, 0.0, 0.0))
		_add("Fingers" + s, Vector3(0.0, 0.0, side * (sin(_t * 0.7 + phase) * 3.0)))
	_place(hips)


func _grind() -> void:
	var strength := 0.92 + 0.08 * sin(_t * 0.31)
	push *= strength
	var lean := push * 9.5
	_add("Hips", Vector3(-lean * 0.35, 0.0, 0.0))
	_add("Spine", Vector3(-lean * 0.45, 0.0, sin(_t * 1.3) * 0.5))
	_add("Chest", Vector3(-lean * 0.35, 0.0, 0.0))
	_add("Neck", Vector3(lean * 0.35, 0.0, 0.0))
	_add("Head", Vector3(lean * 0.45, 0.0, 0.0))
	_place(Vector3(0.0, 0.004 * push, -0.035 * push), Vector3(0.0, 0.0, -STROKE * push))


func _mend() -> void:
	# In with the awl, twist, draw the thread out, back again.
	var c := fposmod(_t / 3.4, 1.0)
	var out := smoothstep(0.30, 0.55, c) - smoothstep(0.72, 1.0, c)
	var dig := smoothstep(0.0, 0.10, c) - smoothstep(0.22, 0.32, c)
	var breath := sin(_t * 1.5)
	_add("Spine", Vector3(-breath * 0.4, 0.0, 0.0))
	_add("Chest", Vector3(breath * 0.7, -out * 3.0, 0.0))
	_add("Head", Vector3(-dig * 2.5 + out * 2.0, -out * 4.0, 0.0))
	_add("HandR", Vector3(0.0, dig * 8.0 * sin(_t * 11.0), -out * 14.0))
	_add("HandL", Vector3(sin(_t * 0.8) * 1.5, 0.0, dig * 2.0))
	_place(Vector3.ZERO, Vector3(0.10, 0.07, 0.02) * out + Vector3(-0.012, -0.012, -0.005) * dig, Vector3(0.0, 0.004 * breath, 0.0))


# --- Bones --------------------------------------------------------------------------------

## Degrees around x (up is positive), y (left), z (toward the left shoulder).
func _add(bone: String, degrees: Vector3) -> void:
	_turn[bone] = (_turn[bone] as Vector3) + degrees if _turn.has(bone) else degrees


var _hips_move := Vector3.ZERO
var _right_move := Vector3.ZERO
var _left_move := Vector3.ZERO


## Hips and hands move by this much this frame. Grinding moves both hands alike.
func _place(hips: Vector3, right := Vector3.ZERO, left := Vector3.INF) -> void:
	_hips_move = hips
	_right_move = right
	_left_move = right if left == Vector3.INF else left


func _solve() -> void:
	for i in _now.size():
		var p := _parent[i]
		_now[i] = _rest[i] if p < 0 else _now[p] * _local[i]
		var title := _skeleton.get_bone_name(i)
		if title == "Hips":
			_now[i].origin += _hips_move
		if _turn.has(title):
			var d: Vector3 = _turn[title]
			_now[i].basis = Basis.from_euler(d * (PI / 180.0)) * _now[i].basis
		if title.begins_with("Hand"):
			_hand(title.right(1), i)
		elif title.begins_with("Foot"):
			_foot(title.right(1), i)
		elif title == "Prop" and _steps > 0.0 and style == Style.STAND:
			_now[i].origin.y += 0.02 * _steps * absf(sin(_step * 0.5))
	for i in _now.size():
		var p := _parent[i]
		var local := _now[i] if p < 0 else _now[p].affine_inverse() * _now[i]
		_skeleton.set_bone_pose_position(i, local.origin)
		_skeleton.set_bone_pose_rotation(i, local.basis.get_rotation_quaternion())


func _hand(s: String, hand: int) -> void:
	var hold: Hold = left_hand if s == "L" else right_hand
	var busy := style in [Style.GRIND, Style.MEND]
	if hold == Hold.FREE and not busy:
		return
	var turn := _now[hand].basis
	var goal := _rest[hand].origin + (_left_move if s == "L" else _right_move)
	if hold == Hold.HIP:
		var carried: Transform3D = _now[_id["Hips"]] * _rest[_id["Hips"]].affine_inverse() * _rest[hand]
		goal = carried.origin
		turn = carried.basis
	else:
		turn = _rest[hand].basis
		var title := "Hand" + s
		if _turn.has(title):
			turn = Basis.from_euler((_turn[title] as Vector3) * (PI / 180.0)) * turn
	_bend(_id["UpperArm" + s], _id["Forearm" + s], hand, goal)
	_now[hand].basis = turn


func _foot(s: String, foot: int) -> void:
	var goal := _rest[foot]
	if style in [Style.GRIND] or _steps <= 0.0:
		pass
	else:   # small steps while being turned around
		var lift := maxf(0.0, sin(_step + (0.0 if s == "L" else PI)))
		goal.origin.y += 0.05 * lift * _steps
	if style == Style.CHILD:
		goal.basis = Basis(Vector3.RIGHT, -maxf(_hips_move.y, 0.0) * 7.0) * goal.basis
		goal.origin.y += maxf(_hips_move.y, 0.0) * 0.8
	_bend(_id["Thigh" + s], _id["Shin" + s], foot, goal.origin)
	_now[foot].basis = goal.basis


## Turns two bones so the end of the second reaches the goal, keeping the elbow or knee on its side.
func _bend(a: int, b: int, c: int, goal: Vector3) -> void:
	var root := _now[a].origin
	var joint := _now[b].origin
	var end := (_now[b] * _local[c]).origin
	var l1 := root.distance_to(joint)
	var l2 := joint.distance_to(end)
	var to := goal - root
	var d := clampf(to.length(), absf(l1 - l2) + 0.01, (l1 + l2) * 0.999)
	var dir := to.normalized()
	var side := joint - root
	side = side - dir * side.dot(dir)
	if side.length() < 0.004:
		side = _rest[b].origin - _rest[a].origin.lerp(_rest[c].origin, 0.5)
		side = side - dir * side.dot(dir)
	side = side.normalized()
	var x := clampf((l1 * l1 + d * d - l2 * l2) / (2.0 * l1 * d), -1.0, 1.0)
	var bent := root + dir * l1 * x + side * l1 * sqrt(1.0 - x * x)
	var first := Basis(Quaternion((joint - root).normalized(), (bent - root).normalized()))
	_now[a].basis = first * _now[a].basis
	_now[b] = _now[a] * _local[b]
	if _turn.has(_skeleton.get_bone_name(b)):   # the bend decides, not the sway
		pass
	end = (_now[b] * _local[c]).origin
	var second := Basis(Quaternion((end - _now[b].origin).normalized(), (root + dir * d - _now[b].origin).normalized()))
	_now[b].basis = second * _now[b].basis
	_now[c] = _now[b] * _local[c]
