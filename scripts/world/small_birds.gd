class_name SmallBirds
extends Node3D
## House sparrows picking seeds off the ground. When someone comes close they burst up together and
## settle again somewhere else near this node. Put the scene anywhere on open ground.

const BIRD := preload("res://assets/models/valley/animals/sparrow.glb")
const STAND := 0.041                 ## Height of the body above the feet.

@export var count := 9
@export var spread := 1.8            ## How far apart they feed.
@export var roam := 9.0              ## How far from this node they may settle.
@export var shy := 4.5               ## They fly when someone is this close.

class Bird:
	var node: Node3D
	var rig: BirdRig
	var from := Vector3.ZERO
	var to := Vector3.ZERO
	var air := -1.0                  ## 0 to 1 while flying, -1 on the ground.
	var wait := 0.0                  ## Time until take-off, or until the next hop.
	var time := 1.0
	var hop := -1.0
	var peck := 0.0
	var beat := 0.0
	var turn := 0.0
	var alarmed := false

var _birds: Array[Bird] = []
var _spot := Vector3.ZERO
var _rest := 0.0
var _world: ValleyWorld
var _hero: Node3D
var _clock := 0.0


func _ready() -> void:
	physics_interpolation_mode = Node.PHYSICS_INTERPOLATION_MODE_OFF
	_world = get_tree().get_first_node_in_group("valley_world") as ValleyWorld
	_hero = get_tree().get_first_node_in_group("player") as Node3D
	_spot = global_position
	for i in count:
		var b := Bird.new()
		b.node = BIRD.instantiate() as Node3D
		b.node.scale = Vector3.ONE * randf_range(0.95, 1.08)
		add_child(b.node)
		b.rig = BirdRig.new(b.node)
		b.rig.standing(true)
		b.turn = randf() * TAU
		b.wait = randf() * 1.5
		b.to = _near(_spot)
		b.node.global_position = b.to + Vector3.UP * STAND
		_birds.append(b)


func _process(delta: float) -> void:
	var camera := get_viewport().get_camera_3d()
	if camera and camera.global_position.distance_squared_to(_spot) > 70.0 * 70.0:
		return                        # too small to be seen
	_clock += delta
	_rest -= delta
	if _hero and _rest < 0.0 and _hero.global_position.distance_to(_spot) < shy + spread * 0.5:
		_startle()
	for b in _birds:
		if b.air >= 0.0:
			_fly(b, delta)
		else:
			_feed(b, delta)


func _startle() -> void:
	_rest = 4.0
	var away := (_spot - _hero.global_position) * Vector3(1, 0, 1)
	var best := _spot
	for k in 8:                       # a place well away from the visitor
		var a := randf() * TAU
		var p := global_position + Vector3(cos(a), 0, sin(a)) * roam * sqrt(randf())
		if p.distance_to(_hero.global_position) > best.distance_to(_hero.global_position) or (p - _spot).dot(away) > 0.0 and k == 0:
			best = p
	_spot = best
	for b in _birds:
		b.alarmed = true
		b.wait = randf() * 0.45


func _near(p: Vector3) -> Vector3:
	var a := randf() * TAU
	p += Vector3(cos(a), 0, sin(a)) * spread * sqrt(randf())
	p.y = _world.height(p.x, p.z) if _world else global_position.y
	return p


func _feed(b: Bird, delta: float) -> void:
	b.wait -= delta
	if b.alarmed and b.wait < 0.0:
		b.alarmed = false
		b.from = b.node.global_position
		b.to = _near(_spot)
		b.time = maxf(b.from.distance_to(b.to) / randf_range(5.0, 6.5), 0.9)
		b.air = 0.0
		b.rig.standing(false)
		return
	var lift := 0.0
	if b.hop >= 0.0:
		b.hop += delta * 7.0
		lift = sin(minf(b.hop, 1.0) * PI) * 0.022
		b.node.global_position = b.from.lerp(b.to, minf(b.hop, 1.0))
		if b.hop >= 1.0:
			b.hop = -1.0
	elif b.wait < 0.0 and not b.alarmed:
		b.wait = randf_range(0.25, 1.6)
		if randf() < 0.55:
			b.peck = 1.0
		else:
			b.turn += randf_range(-1.2, 1.2)
			var way := Vector3(-sin(b.turn), 0, -cos(b.turn)) * randf_range(0.05, 0.11)
			b.from = b.node.global_position
			b.to = b.from + way
			if Vector2(b.to.x - _spot.x, b.to.z - _spot.z).length() > spread:
				b.turn += PI         # do not wander off
				b.to = b.from
			b.to.y = (_world.height(b.to.x, b.to.z) if _world else global_position.y) + STAND
			b.hop = 0.0
	b.peck = maxf(b.peck - delta * 2.4, 0.0)
	var bow := sin(b.peck * PI) * 1.0
	b.node.position.y += lift
	var size := b.node.scale.x
	b.node.basis = Basis(Vector3.UP, b.turn) * Basis(Vector3.RIGHT, 0.42 - bow) * Basis.from_scale(Vector3.ONE * size)
	b.node.position.y -= lift if b.hop < 0.0 else 0.0
	b.rig.bend("Legs", -0.42 + bow)
	b.rig.bend("Tail", 0.15 * sin(_clock * 9.0 + b.turn) * float(b.wait < 0.2) - 0.1)
	b.rig.bend("Head", -0.35 - bow * 0.2, 0.5 * signf(sin(_clock * 1.3 + b.turn * 3.0)) * float(bow < 0.1))


func _fly(b: Bird, delta: float) -> void:
	b.air = minf(b.air + delta / b.time, 1.0)
	var here := _on_way(b, b.air)
	var next := _on_way(b, minf(b.air + 0.03, 1.0))
	var way := next - here
	b.node.global_position = here
	if way.length_squared() > 0.00001:
		b.turn = lerp_angle(b.turn, atan2(-way.x, -way.z), 1.0 - exp(-12.0 * delta))
	var landing := smoothstep(0.82, 1.0, b.air)
	var climb := clampf(atan2(way.y, Vector2(way.x, way.z).length() + 0.001), -0.7, 1.0) * (1.0 - landing)
	b.node.basis = Basis(Vector3.UP, b.turn) * Basis(Vector3.RIGHT, climb * 0.7 + landing * 0.8) * Basis.from_scale(Vector3.ONE * b.node.scale.x)
	# Sparrows beat in short bursts and fall a little with closed wings in between.
	var burst := b.air < 0.35 or b.air > 0.75 or sin(b.air * b.time * 9.0) > -0.35
	b.beat += delta * 14.0
	b.rig.wings(b.beat, 1.15 if burst else 0.0, 0.1, 0.0 if burst else 0.75)
	b.rig.bend("Legs", 1.4 * (1.0 - landing) - 0.6 * landing)
	b.rig.bend("Tail", 0.0 - landing * 0.5)
	b.rig.bend("Head", -climb * 0.5 - landing * 0.6)
	if b.air >= 1.0:
		b.air = -1.0
		b.rig.standing(true)
		b.wait = randf_range(0.2, 1.0)


func _on_way(b: Bird, t: float) -> Vector3:
	var s := t * t * (3.0 - 2.0 * t) * 0.6 + t * 0.4
	var p := b.from.lerp(b.to + Vector3.UP * STAND, s)
	var high := clampf(b.from.distance_to(b.to) * 0.28, 0.8, 3.2)
	p.y += sin(PI * pow(t, 0.7)) * high + sin(t * b.time * 9.0) * 0.08 * sin(PI * t)
	var side := (b.to - b.from).cross(Vector3.UP).normalized()
	return p + side * sin(t * PI * 2.0 + b.time * 20.0) * 0.5 * sin(PI * t)
