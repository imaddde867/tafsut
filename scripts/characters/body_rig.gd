class_name BodyRig
extends Node3D
## A visible body for a fighter, laid over the capsule without touching any combat rule.
##
## It only WATCHES: the fight code keeps moving its weapon pivot exactly as before, and the body
## holds that weapon. Hands follow the weapon, the torso follows the hands, the feet follow the
## real movement. So every timing, reach and warning stays what it was, and deleting the Body
## node from a character scene brings the capsule back.
##
## Lives under Pivot. The model is a set of rigid parts named Hips, Chest, Head, UpperArmL/R,
## ForearmL/R, ThighL/R, ShinL/R, FootL/R, Weapon and optionally CapeTop, CapeLow, each with its
## origin at its joint, hanging down (-y) and facing -z. Any model built that way fits.
## A smooth, skinned model fits too: a Skeleton3D whose bones carry those same names, resting in any
## pose, with Weapon (and any other loose object) as a separate mesh. It may have extra bones:
##   Mid<part>, e.g. MidForearmR: turns half as far as that part does, which keeps elbows and shoulders full.
##   HandR/L with a child GripR/L in the middle of the closed fist, its y pointing along the held shaft
##   toward the thumb: the hand then really holds the weapon, and TwistR/L (lower forearm) turns with it.
##   With hands, `arm` is upper arm and elbow to WRIST; without, elbow to the middle of the hand.
## Subclasses say what the fighter is doing, in _read_state().

@export var model: PackedScene

@export_group("Proportions")
@export var hip_height := 0.88
@export var hip_width := 0.1
@export var waist := 0.08              ## Hips origin to chest origin.
@export var shoulder := Vector3(0.21, 0.38, 0.0)  ## In chest space, right side.
@export var neck := Vector3(0.0, 0.52, 0.0)
@export var arm := Vector2(0.28, 0.285)  ## Upper arm, elbow to hand.
@export var leg := Vector2(0.42, 0.40)   ## Thigh, shin.
@export var ankle := 0.07                ## Ankle above the sole.
@export var thickness := 0.16            ## Half the chest depth: how high it lies on the ground.

@export_group("Weapon")
@export var grip := 0.38               ## The hand holds the weapon this far out from the weapon pivot.
@export var cross_push := 0.42         ## Hand moves forward this much when the weapon crosses the chest.
@export var left_hand_at := 0.3        ## Where the left hand goes on the weapon (toward the tip) with two hands.
@export var elbows := 0.65             ## How far out to the side the elbows point when the arms bend.
@export var weapon_tint := Color.WHITE
@export var centre := 0.0              ## With two hands, pulls the weapon this much toward the middle.

@export_group("Walk")
@export var full_speed := 5.0
@export var stride := Vector2(1.3, 2.5) ## Distance of one full step cycle, slow and at full speed.
@export var step_reach := Vector2(0.28, 0.44)
@export var step_lift := Vector2(0.07, 0.2)
@export var bob := 0.035

## What the fighter is doing now, set by _read_state(). Everything is blended smoothly.
var goal := {
	"crouch": 0.0, "lean": 0.05, "twist_gain": 0.1, "lean_gain": 0.08, "roll": 0.0, "head": 0.0,
	"stance": 0.0, "two_hands": 0.0, "push": 0.0, "tuck": 0.0, "limp": 0.0, "air": 0.0, "kneel": 0.0, "sprint": 0.0,
}
var now := {}
var fall := 0.0            ## 0 standing, 1 lying dead.
var fall_forward := false

var fighter: CharacterBody3D
var visual: Node3D
var weapon_pivot: Node3D
var _parts := {}
var _rest_y := 0.0         ## Height of Visual above the feet: weapon poses are relative to it.
var _phase := 0.0
var _move := Vector3.ZERO  ## Smoothed local velocity.
var _foot_y := [0.0, 0.0]
var _sway := Vector2.ZERO
var _time := randf() * 10.0
var _material: ShaderMaterial   ## Shows hit flashes and warnings.
var _skeleton: Skeleton3D       ## Only for skinned models.
var _bones := {}                ## Part name -> [bone, how the bone sits in the part's frame].
var _placed := {}               ## Parts that were given a place; other bones just follow their parent.
var _rest := {}                 ## Part name -> its transform in the rest pose, in body space.
var _middles: Array = []        ## [half-turning bone, bone it follows, that bone's parent].
var _hands := {"L": Basis.IDENTITY, "R": Basis.IDENTITY}
var _rolls := {"L": 0.0, "R": 0.0}   ## Which way each forearm is rolled.
var _skins: Array[MeshInstance3D] = []
var _overlays := {}             ## Skin -> its glow. Hair needs its own, which knows where the hair is.
var _capsule: Array[VisualInstance3D] = []


func _ready() -> void:
	physics_interpolation_mode = Node.PHYSICS_INTERPOLATION_MODE_OFF
	fighter = get_parent().get_parent() as CharacterBody3D
	visual = get_parent().get_node("Visual")
	weapon_pivot = _find_weapon_pivot()
	_rest_y = visual.position.y
	for n in visual.find_children("*", "VisualInstance3D", true, false):
		_capsule.append(n as VisualInstance3D)
	var m := model.instantiate()
	add_child(m)
	var skeletons := m.find_children("*", "Skeleton3D", true, false)
	if skeletons.is_empty():
		for n in m.find_children("*", "MeshInstance3D", true, false):
			var part := n as MeshInstance3D
			if _material == null:
				_material = part.mesh.surface_get_material(0).duplicate() as ShaderMaterial
			part.material_override = _material
			_parts[String(part.name)] = part
	else:
		_adopt_skeleton(m, skeletons[0] as Skeleton3D)
	now = goal.duplicate()
	show_body(true)


## Swaps between the body and the plain capsule (F2 in the game, to compare).
func show_body(on: bool) -> void:
	visible = on
	for c in _capsule:
		c.visible = not on


func _unhandled_key_input(event: InputEvent) -> void:
	var key := event as InputEventKey
	if key and key.pressed and not key.echo and key.physical_keycode == KEY_F2:
		show_body(not visible)


# --- For subclasses -----------------------------------------------------------------------

func _find_weapon_pivot() -> Node3D:
	return null


func _read_state(_delta: float) -> void:
	pass


## Whole-body spin taken from the fight code's own tumble (dodge roll, knocked onto the back).
func _spin() -> Basis:
	return Basis.IDENTITY


## The point that spin turns around, and where that point ends up: a curled body rolls along the
## ground instead of cartwheeling through the air.
func _spin_centre() -> Vector3:
	return Vector3(0, _rest_y, 0)


func _spin_centre_goes_to() -> Vector3:
	return _spin_centre()


## Place for a subclass to pose bones only its own model has (hanging cloth, a tail), with _place().
func _pose_more(_delta: float) -> void:
	pass


# --- Every frame --------------------------------------------------------------------------

func _process(delta: float) -> void:
	if not visible or delta <= 0.0:
		return
	_time += delta
	_read_state(delta)
	for k: String in goal:
		now[k] = lerpf(now[k], goal[k], 1.0 - exp((-30.0 if k == "tuck" else -16.0) * delta))
	_show_signals()
	for piece: MeshInstance3D in _overlays:
		var own: ShaderMaterial = _overlays[piece]
		if own != _material and piece.material_overlay:
			for key: String in ["flash", "warn_color", "warn"]:
				own.set_shader_parameter(key, _material.get_shader_parameter(key))
	_pose(delta)


func _pose(delta: float) -> void:
	# The weapon, exactly where the fight code has it, in body space.
	var held := visual.get_global_transform_interpolated().affine_inverse() * weapon_pivot.get_global_transform_interpolated()
	var aim := held.basis.orthonormalized()
	var fwd := -aim.z
	var hold := weapon_pivot.position + Vector3(0, _rest_y, 0)
	var left := maxf(-fwd.x, 0.0)
	var both: float = now.two_hands
	var hand := hold + fwd * grip
	hand.x -= centre * both * (1.0 - absf(fwd.x))
	hand.z -= cross_push * left + now.push * clampf(1.0 - fwd.y, 0.0, 1.0)

	# Movement in body space.
	var v := fighter.velocity
	v.y = 0.0
	v = get_parent().get_global_transform_interpolated().basis.inverse() * v
	if fall > 0.0 or now.limp > 0.5:
		v = Vector3.ZERO
	_move = _move.lerp(v, 1.0 - exp(-14.0 * delta))
	var speed := _move.length()
	var run := clampf(speed / full_speed, 0.0, 1.0)
	var walking: float = smoothstep(0.15, 1.2, speed) * (1.0 - now.tuck) * (1.0 - now.air)
	var sprint: float = now.sprint
	var cycle := lerpf(stride.x, stride.y, run) * (1.0 + 0.35 * sprint)  # longer strides, not just faster ones
	_phase = fposmod(_phase + speed * delta / cycle, 1.0)
	var beat := _phase * TAU

	# Torso: it winds up and unwinds with the weapon.
	var twist: float = asin(clampf(-fwd.x, -1.0, 1.0)) * now.twist_gain - sin(beat) * 0.12 * walking * run
	var lean: float = now.lean - fwd.y * now.lean_gain + run * 0.16 * clampf(-_move.z / maxf(speed, 0.1), -0.5, 1.0) + sprint * 0.17 + now.tuck * 1.0
	var breath: float = sin(_time * 1.9) * 0.012 * (1.0 - walking)
	var ground := minf(_foot_y[0], _foot_y[1])
	var hips := Vector3(0, hip_height - now.crouch - now.tuck * 0.32 - run * 0.05 * walking + ground * 0.9, 0)
	hips.y += -absf(sin(beat)) * bob * 2.0 * walking + bob * walking + breath * 0.4
	hips.z += lean * 0.12
	hips.x += sin(beat) * 0.018 * walking
	var hips_basis := Basis(Vector3.UP, twist * 0.35) * Basis(Vector3.RIGHT, -lean * 0.4)
	var chest_basis := Basis(Vector3.UP, twist) * Basis(Vector3.BACK, now.roll) * Basis(Vector3.RIGHT, -lean)
	var chest := hips + hips_basis * Vector3(0, waist, 0)
	_place("Hips", hips, hips_basis)
	_place("Chest", chest, chest_basis)
	var look := Basis(Vector3.UP, twist * 0.15) * Basis(Vector3.BACK, now.roll * 0.4) * Basis(Vector3.RIGHT, -lean * 0.25 - now.head - breath)
	var neck_at := chest + chest_basis * neck
	_place("Head", neck_at, look)

	# Right arm and weapon: the hand goes to the weapon; if that is out of reach the weapon comes along.
	var out_r := chest_basis * Vector3(elbows * 0.92, -0.8, 0.55)
	var limp: float = now.limp
	var root_r := chest + chest_basis * shoulder
	hand = hand.lerp(root_r + Vector3(0.1, -_arm_length("R") * 0.93, -0.12), limp)
	hand.y += breath
	hand += Vector3(0, hips.y - hip_height, 0) * lerpf(0.55, 0.9, now.tuck)
	hand = hand.lerp(chest + chest_basis * Vector3(0.2, 0.1, -0.36), now.tuck)
	if limp > 0.01:
		aim = aim.slerp(Basis(Vector3.RIGHT, -0.75), limp)
	hand = _arm("R", root_r, hand, out_r, aim, 1.0)
	_place("Weapon", hand, aim)

	# Left arm: swings with the walk, or takes the weapon.
	var root_l := chest + chest_basis * Vector3(-shoulder.x, shoulder.y, shoulder.z)
	var length := _arm_length("L")
	var swing: float = sin(beat) * (lerpf(0.12, 0.3, run) + 0.1 * sprint) * walking
	var free := root_l + Vector3(-0.138 * elbows - 0.05 * now.stance, -length * lerpf(0.9, 0.72, maxf(run * walking, now.stance)), -0.08 - swing - 0.12 * now.stance)
	free = free.lerp(root_l + Vector3(-length * 0.62, -length * 0.25, -0.12), now.air)
	free = free.lerp(chest + chest_basis * Vector3(-0.16, 0.08, -0.38), now.tuck)
	free = free.lerp(root_l + Vector3(-0.08, -length * 0.95, -0.1), limp)
	var on_weapon := hand - aim.z * left_hand_at
	_arm("L", root_l, free.lerp(on_weapon, both * (1.0 - limp)), chest_basis * Vector3(-elbows * 1.08, -0.75, 0.5), aim, both * (1.0 - limp))

	# Legs: a planted foot moves back exactly as fast as the body moves on, so feet don't slide.
	var reach := lerpf(step_reach.x, step_reach.y, run) + 0.06 * sprint
	var duty := clampf(2.0 * reach / cycle, 0.2, 0.62)
	var dir := _move / maxf(speed, 0.01)
	for i in 2:
		var side := -1.0 if i == 0 else 1.0
		var p := fposmod(_phase + 0.5 * i, 1.0)
		var along := 0.0
		var lift := 0.0
		var tip := 0.0
		if p < duty:
			along = 1.0 - 2.0 * p / duty
			tip = -0.5 * smoothstep(-0.3, -1.0, along) * run
		else:
			var t := (p - duty) / (1.0 - duty)
			along = -1.0 + 2.0 * smoothstep(0.0, 1.0, t)
			lift = sin(PI * t) * lerpf(step_lift.x, step_lift.y, run)
			tip = lerpf(-0.9, 0.25, t) * run
		var foot := Vector3(side * (hip_width * 1.15 + 0.07 * now.stance + 0.03 * now.crouch), ankle, 0.0)
		foot.z += side * 0.2 * now.stance * (1.0 - walking) + side * 0.04
		foot += dir * reach * along * walking
		foot.y += lift * walking
		_foot_y[i] = lerpf(_foot_y[i], _ground_under(foot), 1.0 - exp(-18.0 * delta))
		foot.y += _foot_y[i]
		var kneel: float = now.kneel * (1.0 if i == 1 else 0.0)
		foot = foot.lerp(Vector3(side * hip_width * 1.4, ankle + 0.06, 0.42), kneel)
		foot = foot.lerp(hips + Vector3(side * 0.12, -0.36, -0.22 + 0.1 * i), maxf(now.tuck, 0.0))
		foot = foot.lerp(hips + Vector3(side * hip_width * 1.3, -(leg.x + leg.y) * (0.72 if i == 0 else 0.86), -0.2 if i == 0 else 0.18), now.air)
		tip = lerpf(tip, -0.9, maxf(kneel, now.air * 0.6)) if fall <= 0.0 else -0.5 * fall
		var hip := hips + hips_basis * Vector3(side * hip_width, -0.02, 0)
		var end := _limb("Thigh" + "LR"[i], "Shin" + "LR"[i], hip, foot, leg.x, leg.y, Vector3(side * 0.18, 0.0, -1.0))
		_place("Foot" + "LR"[i], end, Basis(Vector3.UP, -side * 0.18) * Basis(Vector3.RIGHT, tip * (1.0 - now.tuck)))

	_pose_cape(delta, chest, chest_basis, run * walking)
	_pose_more(delta)
	_place_whole()
	_move_bones()


## The whole body: the tumble of the fight code around a lowered centre, or falling down dead.
func _place_whole() -> void:
	var spin := _spin()
	transform = Transform3D(spin, _spin_centre_goes_to() - spin * _spin_centre())
	if now.tuck > 0.01:  # curled up: whatever part is lowest rolls on the ground
		var low := INF
		for part: String in ["Head", "Hips", "Chest", "FootL", "FootR"]:
			var t := (_parts[part] as Node3D).transform
			var at := t * Vector3(0, 0.14, 0) if part == "Head" else t.origin
			low = minf(low, (transform * at).y - (0.17 if part in ["Head", "Hips", "Chest"] else ankle))
		transform.origin.y -= low * minf(now.tuck * 1.5, 1.0)
	var squash := clampf(visual.scale.y, 0.85, 1.1) if fall <= 0.0 else 1.0
	transform.basis = transform.basis.scaled_local(Vector3(2.0 - squash, squash, 2.0 - squash))
	if fall > 0.0:
		var a := fall * fall * (1.0 if fall_forward else -1.0) * 1.5
		transform = Transform3D(Basis(Vector3.RIGHT, -a), Vector3(0, thickness * fall, 0))


func _pose_cape(delta: float, chest: Vector3, chest_basis: Basis, run: float) -> void:
	if not _parts.has("CapeTop"):
		return
	_sway.x = lerpf(_sway.x, run * 0.75 + now.air * 0.7 + 0.06, 1.0 - exp(-9.0 * delta))
	_sway.y = lerpf(_sway.y, _sway.x, 1.0 - exp(-6.0 * delta))
	var flutter := sin(_time * 9.0) * 0.07 * run + sin(_time * 1.3) * 0.02
	var turn := Basis(Vector3.UP, chest_basis.get_euler().y)
	var top := chest + chest_basis * Vector3(0, 0.36, 0.02)
	var hang := maxf(_sway.x + flutter, -chest_basis.get_euler().x * -0.2)
	var b1 := turn * Basis(Vector3.RIGHT, -hang)
	_place("CapeTop", top, b1)
	_place("CapeLow", top + b1 * Vector3(0, -0.33, 0), turn * Basis(Vector3.RIGHT, -(_sway.y * 1.25 - flutter * 1.4)))


# --- Skinned models -----------------------------------------------------------------------

const LIMB_ENDS := {"UpperArmL": "ForearmL", "UpperArmR": "ForearmR", "ThighL": "ShinL", "ThighR": "ShinR",
		"ShinL": "FootL", "ShinR": "FootR"}


## Every bone gets an invisible stand-in that is posed like a rigid part; the bones then copy those.
func _adopt_skeleton(root: Node3D, skeleton: Skeleton3D) -> void:
	_skeleton = skeleton
	_material = ShaderMaterial.new()
	_material.shader = preload("res://assets/shaders/body_signal.gdshader")
	for n in root.find_children("*", "MeshInstance3D", true, false):
		var piece := n as MeshInstance3D
		_skins.append(piece)
		_overlays[piece] = _material
		var look := piece.get_active_material(0) as BaseMaterial3D
		if look and look.transparency != BaseMaterial3D.TRANSPARENCY_DISABLED:
			var own := _material.duplicate() as ShaderMaterial
			own.set_shader_parameter("shape", look.albedo_texture)
			own.set_shader_parameter("cut", 0.35)
			_overlays[piece] = own
		if piece.skin == null and piece.get_parent() is not BoneAttachment3D:
			_parts[String(piece.name)] = piece
		if look and piece.name == &"Weapon" and weapon_tint != Color.WHITE:
			look = look.duplicate() as BaseMaterial3D
			look.albedo_color = weapon_tint
			piece.set_surface_override_material(0, look)
	var place := global_transform.affine_inverse() * skeleton.global_transform
	for bone in skeleton.get_bone_count():
		var title := skeleton.get_bone_name(bone)
		var rest := place * skeleton.get_bone_global_rest(bone)
		var turn := Basis.IDENTITY
		var end: int = skeleton.find_bone(LIMB_ENDS[title]) if LIMB_ENDS.has(title) else -1
		if end >= 0:
			turn = _hang((place * skeleton.get_bone_global_rest(end)).origin - rest.origin)
		elif title.begins_with("Forearm"):   # its length runs along the bone to the hand
			turn = _hang(rest.basis.y)
		var stand_in := Node3D.new()
		stand_in.name = "Part" + title
		stand_in.transform = Transform3D(turn, rest.origin)
		add_child(stand_in)
		_parts[title] = stand_in
		_rest[title] = stand_in.transform
		_bones[title] = [bone, stand_in.transform.affine_inverse() * rest]
		if title.begins_with("Mid"):
			_middles.append([bone, title.trim_prefix("Mid"), skeleton.get_bone_parent(bone)])


func _move_bones() -> void:
	if _skeleton == null:
		return
	var back := (global_transform.affine_inverse() * _skeleton.global_transform).affine_inverse()
	for title: String in _bones:   # in bone order, parents first
		if _placed.has(title):
			_skeleton.set_bone_global_pose(_bones[title][0], back * (_parts[title] as Node3D).transform * _bones[title][1])
	for m: Array in _middles:
		var child: int = _bones[m[1]][0]
		var now_child := _skeleton.get_bone_global_pose(child)
		var a := _turned(m[2])
		var b := _turned(child)
		_skeleton.set_bone_global_pose(m[0], Transform3D(Basis(a.slerp(b, 0.5)) * _skeleton.get_bone_global_rest(m[0]).basis, now_child.origin))


## How far a bone has turned since its rest pose.
func _turned(bone: int) -> Quaternion:
	return (_skeleton.get_bone_global_pose(bone).basis * _skeleton.get_bone_global_rest(bone).basis.inverse()).get_rotation_quaternion()


# --- Arms with real hands ------------------------------------------------------------------

func _arm_length(side: String) -> float:
	var length := arm.x + arm.y
	if _rest.has("Grip" + side):
		length += ((_rest["Grip" + side] as Transform3D).origin - (_rest["Hand" + side] as Transform3D).origin).length()
	return length


## An arm reaching for a point with the middle of its hand. `holding` 1 closes the fist around the
## weapon, 0 lets the hand hang in line with the forearm. Returns where the hand really is.
func _arm(side: String, root: Vector3, target: Vector3, bend: Vector3, aim: Basis, holding: float) -> Vector3:
	if not _rest.has("Grip" + side):
		return _limb("UpperArm" + side, "Forearm" + side, root, target, arm.x, arm.y, bend)
	var rest_hand: Transform3D = _rest["Hand" + side]
	var grip_at := (_rest["Grip" + side] as Transform3D).origin - rest_hand.origin
	var shaft := (_bones["Grip" + side][1] as Transform3D).basis.y.normalized()
	var rest_root: Vector3 = _rest["UpperArm" + side].origin
	var rest_elbow: Vector3 = _rest["Forearm" + side].origin
	var hinge := (rest_elbow - rest_root).cross(rest_hand.origin - rest_elbow)
	var upper_rest := _along(rest_elbow - rest_root, hinge)
	var lower_rest := _along(rest_hand.origin - rest_elbow, hinge)
	var held: Basis = _hands[side]
	var wrist := Vector3.ZERO
	var elbow := Vector3.ZERO
	var lower := Basis.IDENTITY
	var roll := 0.0
	for i in 10:   # the wrist depends on how the hand turns, and the hand on where the wrist is
		var before := held.get_rotation_quaternion()
		wrist = target - held * grip_at
		var to := wrist - root
		var d := clampf(to.length(), absf(arm.x - arm.y) + 0.08, (arm.x + arm.y) * 0.99)
		var dir := to.normalized()
		var out := (bend - dir * bend.dot(dir)).normalized()
		var c := clampf((arm.x * arm.x + d * d - arm.y * arm.y) / (2.0 * arm.x * d), -1.0, 1.0)
		elbow = root + dir * arm.x * c + out * arm.x * sqrt(1.0 - c * c)
		wrist = root + dir * d
		hinge = (elbow - root).cross(wrist - elbow)
		lower = _along(wrist - elbow, hinge) * lower_rest.inverse()
		# First the forearm rolls, as far as a real one can; what is left bends the wrist.
		var axis := (wrist - elbow).normalized()
		var wanted := -aim.z
		var now_shaft := (lower * shaft).normalized()
		var flat_a := now_shaft - axis * now_shaft.dot(axis)
		var flat_b := wanted - axis * wanted.dot(axis)
		roll = 0.0
		if flat_a.length() > 0.05 and flat_b.length() > 0.05:
			var angle := flat_a.signed_angle_to(flat_b, axis)
			# Straight behind, left and right are equally far: stay on the side it was on.
			if absf(angle) > 1.9 and angle * float(_rolls[side]) < 0.0:
				angle = -angle
			_rolls[side] = signf(angle)
			roll = clampf(angle, -1.9, 1.9) * smoothstep(0.05, 0.35, flat_b.length()) * holding
		held = Basis(axis, roll) * lower
		now_shaft = (held * shaft).normalized()
		var tilt := now_shaft.cross(wanted)
		if tilt.length() > 0.001:
			held = Basis(tilt.normalized(), minf(now_shaft.angle_to(wanted), 1.25) * holding) * held
		# Only part of the way each time: full steps can swing back and forth forever.
		var after := held.get_rotation_quaternion()
		held = Basis(before.slerp(after, 0.4))
		if i > 1 and before.angle_to(after) < 0.004:
			break
	_hands[side] = held
	_place("UpperArm" + side, root, _along(elbow - root, hinge) * upper_rest.inverse() * _rest["UpperArm" + side].basis)
	_place("Forearm" + side, elbow, lower * _rest["Forearm" + side].basis)
	_place("Twist" + side, elbow, Basis((wrist - elbow).normalized(), roll) * lower)
	_place("Hand" + side, wrist, held)
	return wrist + held * grip_at


## A frame running along a limb, turned so that its x is the elbow's hinge.
func _along(down: Vector3, hinge: Vector3) -> Basis:
	var y := -down.normalized()
	var x := (hinge - y * hinge.dot(y)).normalized()
	return Basis(x, y, x.cross(y))


# --- Helpers ------------------------------------------------------------------------------

func _place(part: String, at: Vector3, b: Basis) -> void:
	if _parts.has(part):
		(_parts[part] as Node3D).transform = Transform3D(b, at)
		_placed[part] = true


## Two bones from root toward target, bending toward `bend`. Returns where the end really is.
func _limb(a: String, b: String, root: Vector3, target: Vector3, l1: float, l2: float, bend: Vector3) -> Vector3:
	var to := target - root
	var d := clampf(to.length(), absf(l1 - l2) + 0.08, (l1 + l2) * 0.995)
	var dir := to.normalized() if to.length() > 0.001 else Vector3.DOWN
	var side := (bend - dir * bend.dot(dir)).normalized()
	var c := clampf((l1 * l1 + d * d - l2 * l2) / (2.0 * l1 * d), -1.0, 1.0)
	var joint := root + dir * l1 * c + side * l1 * sqrt(1.0 - c * c)
	var end := root + dir * d
	_place(a, root, _hang(joint - root))
	_place(b, joint, _hang(end - joint))
	return end


## Basis whose -y points along `down`, turned as little as possible away from facing -z.
func _hang(down: Vector3) -> Basis:
	var y := -down.normalized()
	var x := y.cross(Vector3.BACK)
	x = Vector3.RIGHT if x.length() < 0.05 else x.normalized()
	return Basis(x, y, x.cross(y))


## Height of the ground under a foot, relative to where the fighter stands.
func _ground_under(foot: Vector3) -> float:
	if not fighter.is_on_floor() or now.tuck > 0.3 or fall > 0.0:
		return 0.0
	var frame := (get_parent() as Node3D).get_global_transform_interpolated()
	var size := frame.basis.get_scale().y
	var at := frame * Vector3(foot.x, 0.0, foot.z)
	var q := PhysicsRayQueryParameters3D.create(at + Vector3(0, 0.5 * size, 0), at - Vector3(0, 0.45 * size, 0), 1)
	var hit := get_world_3d().direct_space_state.intersect_ray(q)
	return clampf((hit.position.y - at.y) / size, -0.35, 0.35) if hit else 0.0


## Copies the capsule's hit flash. Subclasses add their own signals.
func _show_signals() -> void:
	var mesh := visual.get_node("Mesh") as MeshInstance3D
	var overlay := mesh.material_overlay as StandardMaterial3D
	_material.set_shader_parameter("flash", overlay.albedo_color if overlay else Color(1, 1, 1, 0))
	if _skeleton:   # an overlay costs a second drawing, so only while there is something to show
		var showing: bool = overlay != null or _warns()
		for piece in _skins:
			piece.material_overlay = _overlays[piece] if showing else null


## Subclasses with a warning glow say here when it is on.
func _warns() -> bool:
	return false
