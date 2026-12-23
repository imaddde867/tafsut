extends SceneTree
## Bakes the walkable area of the whole valley, so the Brute finds its way wherever it follows the hero.
## Run after rebuilding the land or moving a villager:
##   godot --headless --path . --script res://tools/bake_valley_navmesh.gd

const OUT := "res://assets/models/first_valley/stones_navmesh.tres"


func _initialize() -> void:
	_run()


func _run() -> void:
	var world := ValleyWorld.new()
	root.add_child(world)
	await physics_frame
	# Low rocks look like steps to the baker, but the giant can't climb them: make them tall here.
	for c in world.get_node("Solid").get_children():
		((c as CollisionShape3D).shape as BoxShape3D).size.y += 3.0
		(c as CollisionShape3D).position.y += 1.5
	_add_people(world)
	var nav := NavigationMesh.new()
	nav.geometry_parsed_geometry_type = NavigationMesh.PARSED_GEOMETRY_STATIC_COLLIDERS
	nav.geometry_collision_mask = 9  # world and boundary
	nav.cell_size = 0.25
	nav.cell_height = 0.25
	nav.agent_radius = 0.5
	nav.agent_height = 2.0
	nav.agent_max_climb = 0.25
	nav.agent_max_slope = 42.0
	nav.filter_baking_aabb = AABB(Vector3(-100, -10, -115), Vector3(215, 60, 230))
	var source := NavigationMeshSourceGeometryData3D.new()
	NavigationServer3D.parse_source_geometry_data(nav, source, world)
	NavigationServer3D.bake_from_source_geometry_data(nav, source)
	print("polygons: ", nav.get_polygon_count())
	print("saved: ", error_string(ResourceSaver.save(nav, OUT)))
	quit(int(nav.get_polygon_count() == 0))


## The villagers stand in the level scene, not in the land. They are solid, so he has to walk around them too.
func _add_people(world: ValleyWorld) -> void:
	var level := (load("res://scenes/levels/first_valley.tscn") as PackedScene).instantiate()
	for thing in level.get_node("Life").get_children():
		var shape := thing.get_node_or_null("Body/Shape") as CollisionShape3D
		if shape == null:
			continue
		var at := (thing as Node3D).position
		var column := CylinderShape3D.new()
		column.radius = shape.shape.get("radius")
		column.height = 4.0
		var copy := CollisionShape3D.new()
		copy.shape = column
		var body := StaticBody3D.new()
		body.add_child(copy)
		body.position = Vector3(at.x, world.height(at.x, at.z) + 2.0, at.z)
		world.add_child(body)
		print("around ", thing.name)
	level.free()
