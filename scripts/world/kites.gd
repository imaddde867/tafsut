extends Node3D
## Black kites circling on the warm air. Seen from the village, they mark the standing stones.
## They sail on still wings, steer with the forked tail and beat a few times now and then.

const KITE := preload("res://assets/models/valley/animals/kite.glb")

@export var count := 5
@export var radius := 15.0
@export var height := 17.0

var _birds: Array[Node3D] = []
var _rigs: Array[BirdRig] = []
var _beat: PackedFloat32Array
var _power: PackedFloat32Array
var _t := 0.0


func _ready() -> void:
	physics_interpolation_mode = Node.PHYSICS_INTERPOLATION_MODE_OFF
	for i in count:
		var b := KITE.instantiate() as Node3D
		b.scale = Vector3.ONE * _size(i)
		add_child(b)
		_birds.append(b)
		_rigs.append(BirdRig.new(b))
		_beat.append(0.0)
		_power.append(0.0)


func _process(delta: float) -> void:
	_t += delta
	for i in _birds.size():
		var b := _birds[i]
		var here := _place(i, _t)
		var ahead := _place(i, _t + 0.1)
		var further := _place(i, _t + 0.2)
		b.position = here
		# Nose along the path, and leaning into the turn as steeply as the turn is tight.
		var way := (ahead - here) / 0.1
		var pull := ((further - ahead) - (ahead - here)) / 0.01
		var left := Vector3(way.z, 0.0, -way.x).normalized()
		var lean := clampf(atan2(pull.dot(left), 9.8) + 0.06 * sin(_t * 0.9 + i), -0.9, 0.9)
		b.basis = Basis(Vector3.UP, atan2(-way.x, -way.z)) * Basis(Vector3.RIGHT, atan2(way.y, Vector2(way.x, way.z).length()) * 0.6) * Basis(Vector3.BACK, lean) * Basis.from_scale(Vector3.ONE * _size(i))
		# A few slow strokes, then a long glide.
		var beating := sin(_t * 0.5 + i * 2.0) > 0.72
		_power[i] = move_toward(_power[i], 0.62 if beating else 0.0, delta * 0.9)
		_beat[i] = _beat[i] + delta * 2.5 if _power[i] > 0.01 else 0.25
		var air := 0.03 * sin(_t * 1.7 + i * 1.3) + 0.02 * sin(_t * 3.1 + i)
		_rigs[i].wings(_beat[i], _power[i], 0.05 + air)
		_rigs[i].bend("Tail", 0.05 * sin(_t * 0.8 + i), 0.0, 0.45 * sin(_t * 0.7 + i * 2.2) - lean * 0.4)
		_rigs[i].bend("Head", -0.12, 0.35 * sin(_t * 0.4 + i * 3.0), -lean * 0.5)


func _size(i: int) -> float:
	return 1.12 + 0.05 * (i % 3)


func _place(i: int, t: float) -> Vector3:
	var a := t * (0.3 + 0.03 * i) + i * 2.1
	var r := radius * (0.6 + 0.2 * (i % 3)) + 2.0 * sin(t * 0.2 + i)
	return Vector3(cos(a) * r, height + i * 1.8 + 1.5 * sin(t * 0.3 + i * 1.7), sin(a) * r)
