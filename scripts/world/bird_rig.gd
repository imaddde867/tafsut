class_name BirdRig
extends RefCounted
## Moves the wings, tail and head of a bird: arm, forearm and hand follow each other through a beat,
## and the wing half closes on the way up, as real wings do.

const PARTS: Array[String] = ["Hips", "Head", "Tail", "ArmL", "ForeL", "HandL", "ArmR", "ForeR", "HandR", "Legs", "Fold"]

var _skeleton: Skeleton3D
var _bone: Dictionary[String, int] = {}
var _before: Dictionary[String, Quaternion] = {}
var _after: Dictionary[String, Quaternion] = {}


func _init(model: Node3D) -> void:
	_skeleton = model.find_children("*", "Skeleton3D", true, false)[0] as Skeleton3D
	for part in PARTS:
		var b := _skeleton.find_bone(part)
		if b < 0:
			continue
		_bone[part] = b
		var own := _skeleton.get_bone_global_rest(b).basis.get_rotation_quaternion()
		var p := _skeleton.get_bone_parent(b)
		var parent := _skeleton.get_bone_global_rest(p).basis.get_rotation_quaternion() if p >= 0 else Quaternion.IDENTITY
		_before[part] = parent.inverse()
		_after[part] = own


## Turns a part from its rest, seen from the bird: x nods up, y looks to the left, z tilts.
func bend(part: String, x: float, y := 0.0, z := 0.0) -> void:
	if not _bone.has(part):
		return
	_skeleton.set_bone_pose_rotation(_bone[part], _before[part] * Quaternion.from_euler(Vector3(x, y, z)) * _after[part])


## `beat` counts strokes (1.0 is a full one), `power` is their size, `raised` holds the wings above the
## back, `closed` goes from 0 spread to 1 pulled in.
func wings(beat: float, power: float, raised := 0.12, closed := 0.0) -> void:
	var a := beat * TAU
	var up := maxf(cos(a), 0.0) * power          # part of the stroke in which the wing rises
	for s: float in [1.0, -1.0]:                 # left, right
		var side := "L" if s > 0.0 else "R"
		var open := 1.0 - closed
		var arm := (raised + sin(a) * power * 0.75) * open
		var fore := (sin(a - 0.5) * power * 0.35 - raised * 0.3) * open
		var hand := (sin(a - 1.0) * power * 0.55 - raised * 0.2) * open
		# Seen from above the left wing opens to the left; sweeping back turns it counter-clockwise.
		bend("Arm" + side, 0.0, s * (0.25 * up + 1.05 * closed), -s * arm)
		bend("Fore" + side, 0.0, s * (-0.45 * up - 2.05 * closed), -s * fore)
		bend("Hand" + side, 0.0, s * (0.75 * up + 2.35 * closed), -s * hand)


## A standing bird shows a second pair of wings, modelled closed; the open ones shrink away.
func standing(yes: bool) -> void:
	if not _bone.has("Fold"):
		return
	for part: String in ["ArmL", "ArmR"]:
		_skeleton.set_bone_pose_scale(_bone[part], Vector3.ONE * (0.001 if yes else 1.0))
	_skeleton.set_bone_pose_scale(_bone["Fold"], Vector3.ONE * (1.0 if yes else 0.001))
