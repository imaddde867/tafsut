extends SceneTree
## Bakes the walkable area around the standing stones, so the Brute can find its way around them.
## Run after rebuilding the land:
##   godot --headless --path . --script res://tools/bake_valley_navmesh.gd

const OUT := "res://assets/models/first_valley/stones_navmesh.tres"


func _initialize() -> void:
	_run()


func _run() -> void:
	var world := ValleyWorld.new()
	root.add_child(world)
	await physics_frame
	var nav := NavigationMesh.new()
	nav.geometry_parsed_geometry_type = NavigationMesh.PARSED_GEOMETRY_STATIC_COLLIDERS
	nav.geometry_collision_mask = 9  # world and boundary
	nav.cell_size = 0.25
	nav.cell_height = 0.25
	nav.agent_radius = 0.5
	nav.agent_height = 2.0
	nav.agent_max_climb = 0.25
	nav.agent_max_slope = 42.0
	nav.filter_baking_aabb = AABB(Vector3(-46, 2, -98), Vector3(80, 24, 80))
	var source := NavigationMeshSourceGeometryData3D.new()
	NavigationServer3D.parse_source_geometry_data(nav, source, world)
	NavigationServer3D.bake_from_source_geometry_data(nav, source)
	print("polygons: ", nav.get_polygon_count())
	print("saved: ", error_string(ResourceSaver.save(nav, OUT)))
	quit(int(nav.get_polygon_count() == 0))
