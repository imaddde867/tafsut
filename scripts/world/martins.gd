extends Node3D
## Crag martins hunting flies along a rock face or above roofs: fast sweeping loops, short bursts of
## beats, long glides. Put this node at the middle of the air they should hunt in.

const BIRD := preload("res://assets/models/valley/animals/martin.glb")

@export var count := 7
@export var room := Vector3(11, 3.0, 8)     ## Half the size of their piece of sky.
@export var speed := 7.5

var _birds: Array[Node3D] = []
var _rigs: Array[BirdRig] = []
var _beat: PackedFloat32Array
var _power: PackedFloat32Array
var _t: PackedFloat32Array


func _ready() -> void:
	physics_interpolation_mode = Node.PHYSICS_INTERPOLATION_MODE_OFF
	for i in count:
		var b := BIRD.instantiate() as Node3D
		add_child(b)
		_birds.append(b)
		_rigs.append(BirdRig.new(b))
		_beat.append(randf())
		_power.append(0.0)
		_t.append(randf() * 200.0)


func _process(delta: float) -> void:
	for i in _birds.size():
		var here := _place(i, _t[i])
		var ahead := _place(i, _t[i] + 0.05)
		_t[i] += delta * speed / maxf((ahead - here).length() / 0.05, 1.0)    # even speed along the loop
		here = _place(i, _t[i])
		ahead = _place(i, _t[i] + 0.05)
		var further := _place(i, _t[i] + 0.1)
		var way := ahead - here
		var left := Vector3(way.z, 0.0, -way.x).normalized()
		var tight := ((further - ahead).normalized() - way.normalized()).dot(left) / maxf(way.length(), 0.01)
		var lean := clampf(atan(tight * speed * speed / 9.8), -1.25, 1.25)
		var b := _birds[i]
		b.position = here
		b.basis = Basis(Vector3.UP, atan2(-way.x, -way.z)) * Basis(Vector3.RIGHT, atan2(way.y, Vector2(way.x, way.z).length())) * Basis(Vector3.BACK, lean)
		var beating := way.y > 0.02 or sin(_t[i] * 3.0 + i) > 0.5
		_power[i] = move_toward(_power[i], 0.8 if beating else 0.0, delta * 5.0)
		_beat[i] = _beat[i] + delta * 8.0 if _power[i] > 0.01 else 0.25
		_rigs[i].wings(_beat[i], _power[i], 0.04, 0.0 if beating else 0.12)


func _place(i: int, t: float) -> Vector3:
	var k := i * 1.7
	return room * Vector3(sin(t * 0.61 + k) * 0.75 + 0.25 * sin(t * 1.37 + k * 2.0),
		0.7 * sin(t * 0.83 + k * 1.3) + 0.3 * sin(t * 1.9 + k),
		cos(t * 0.52 + k * 0.7) * 0.7 + 0.3 * sin(t * 1.21 + k * 3.0))
