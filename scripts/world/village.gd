@tool
extends Node3D
## The village, put in place by tools/look/place_village.py. Small things stop being drawn far away,
## and copies with a tint in their metadata get it here.

const SMALL_THINGS_UNTIL := 75.0


func _ready() -> void:
	for thing in $Things.get_children():
		if thing is NearFar:
			continue
		var tint: Color = thing.get_meta("tint", Color.WHITE)
		for mesh: MeshInstance3D in thing.find_children("*", "MeshInstance3D", true, false):
			mesh.visibility_range_end = SMALL_THINGS_UNTIL
			mesh.set_instance_shader_parameter("tint", tint)
