class_name Combatant
extends CharacterBody3D
## Anything that can be hit: the hero, every enemy, training dummies.
## Attack code only talks to this API, so new enemy types plug in without touching the hero.

signal health_changed(current: int, maximum: int)

@export var max_health := 100
@export var aim_height := 1.3   ## Height of the chest, where a lock-on aims.

var health := 0


func _ready() -> void:
	health = max_health


func is_alive() -> bool:
	return health > 0


## True if a wall or stone stands between the two chests: no blow gets through.
func is_walled_off_from(other: Node3D) -> bool:
	var chest := Vector3(0, 1.3, 0)
	var q := PhysicsRayQueryParameters3D.create(global_position + chest, other.global_position + chest, 1)
	return not get_world_3d().direct_space_state.intersect_ray(q).is_empty()


func take_hit(_hit: HitData) -> void:
	push_error("%s does not implement take_hit()" % name)


## Poise damage outside a normal hit (the hero's perfect guard). Default: no poise.
func apply_poise(_amount: float) -> void:
	pass


## True while it is after the hero. Sprinting only costs stamina then.
func is_hunting() -> bool:
	return false


## True during a dodge. A charging enemy loses its aim then.
func is_dodging() -> bool:
	return false


## True while a Fatal Attack is allowed on this combatant.
func is_groggy() -> bool:
	return false


func take_fatal(_damage: int, _knockback: Vector3) -> void:
	pass
