extends Node3D
## A small herd crossing the plain under the lookout, out of reach. A long slow walk there and back,
## with a wide turn at each end.

const ELEPHANT := preload("res://assets/models/valley/animals/elephant.glb")
const TURN := 3.5                      ## Radius of the turn at both ends, in metres.

@export var walk := Vector3(0, 0, 44)  ## From this node to the far end of their walk.
@export var speed := 0.75
@export var sizes: Array[float] = [1.0, 0.86, 0.5, 0.94]

var _herd: Array[Node3D] = []
var _rigs: Array[AnimalRig] = []
var _was: PackedVector3Array
var _t := 0.0
var _world: ValleyWorld


func _ready() -> void:
	physics_interpolation_mode = Node.PHYSICS_INTERPOLATION_MODE_OFF
	_world = get_tree().get_first_node_in_group("valley_world") as ValleyWorld
	for i in sizes.size():
		var e := ELEPHANT.instantiate() as Node3D
		e.scale = Vector3.ONE * sizes[i]
		add_child(e)
		_place(i, e)
		_herd.append(e)
		_was.append(e.global_position)
		var rig := AnimalRig.new(e, e)
		rig.stride = Vector2(1.75, 2.6)
		rig.fast = 2.5
		rig.trot_at = 99.0             # elephants never trot
		rig.run_at = 99.0
		rig.lift = 0.13
		rig.fold = 0.55
		rig.bob = 0.012
		if _world:
			rig.ground = _world.height
		_rigs.append(rig)


func _process(delta: float) -> void:
	_t += delta
	for i in _herd.size():
		_place(i, _herd[i])
		_move_body(i, delta)


## Two long sides joined by half circles, each animal a little beside the one before it.
func _place(i: int, e: Node3D) -> void:
	var length := walk.length()
	var s := fposmod(_t * speed - i * 5.0 + 12.0, (length + PI * TURN) * 2.0)
	var here := _path(s, i)
	var ahead := _path(s + 0.6, i)
	here.y = _world.height(here.x, here.z) if _world else global_position.y
	e.global_position = here
	e.rotation.y = atan2(here.x - ahead.x, here.z - ahead.z)


func _path(s: float, i: int) -> Vector3:
	var length := walk.length()
	var dir := walk / length
	var side := dir.cross(Vector3.UP)
	var half := length + PI * TURN
	s = fposmod(s, half * 2.0)
	var back := s >= half
	s -= half if back else 0.0
	var along := minf(s, length)
	var across := TURN
	if s > length:
		var a := (s - length) / TURN
		along = length + sin(a) * TURN
		across = cos(a) * TURN
	if back:
		along = length - along
		across = -across
	var spread := sin(i * 2.4) * 3.0 + sin(along * 0.12 + i) * 1.2
	return global_position + dir * along + side * (across + spread)


func _move_body(i: int, delta: float) -> void:
	var e := _herd[i]
	var rig := _rigs[i]
	rig.step(delta, (e.global_position - _was[i]) / maxf(delta, 0.0001))
	_was[i] = e.global_position
	var t := _t + i * 7.3
	var beat := rig.phase * TAU
	# The head nods with the front feet, the trunk hangs and swings after it, the ears fan.
	rig.bend("Neck", 0.03 * sin(beat * 2.0) - 0.05, 0.05 * sin(t * 0.31))
	rig.bend("Head", 0.04 * sin(beat * 2.0 - 0.6), 0.08 * sin(t * 0.31 + 0.5), 0.03 * sin(beat))
	for k in 5:
		var lag := 0.55 * k
		rig.bend("Trunk%d" % (k + 1), 0.05 * sin(beat * 2.0 - lag) + 0.05 * sin(t * 0.43 + lag), 0.0, (0.05 + 0.025 * k) * sin(beat - lag))
	var fan := maxf(sin(t * 0.5), -0.2) * 0.22
	for s: float in [1.0, -1.0]:
		var side := "L" if s > 0.0 else "R"
		var open := 0.18 + fan * sin(t * 2.6 + s * 0.2) + 0.03 * sin(beat * 2.0)
		rig.bend("Ear" + side, 0.0, s * open)
		rig.bend("EarTip" + side, 0.0, s * (fan * sin(t * 2.6 - 0.8) * 1.2))
	for k in 3:
		rig.bend("Tail%d" % (k + 1), 0.04 * sin(beat * 2.0 - k), 0.0, 0.10 * sin(beat + t * 0.4 - k * 0.6))
	rig.apply()
