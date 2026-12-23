class_name ArenaBoundary
extends StaticBody3D
## Invisible ring that keeps fighters inside a round arena.
##
## It lives on its own physics layer (4, "boundary"): the hero and enemies collide with it, the
## camera does not, so the camera can drift out over a low wall instead of being squeezed in.
## A plain ring has no corners, so an enemy walking straight at the hero can never get stuck.

@export var radius := 11.6     ## Distance from the center to the inner face.
@export var height := 8.0      ## Tall enough that a jump on top of a wall can't clear it.
@export var segments := 48


func _ready() -> void:
	collision_layer = 8
	collision_mask = 0
	var shape := BoxShape3D.new()
	shape.size = Vector3(TAU * (radius + 1.0) / segments + 0.1, height, 1.0)
	for i in segments:
		var angle := TAU * i / segments
		var piece := CollisionShape3D.new()
		piece.shape = shape
		piece.rotation.y = angle
		piece.position = Vector3(sin(angle), 0.0, cos(angle)) * (radius + 0.5) + Vector3(0, height * 0.5, 0)
		add_child(piece)
