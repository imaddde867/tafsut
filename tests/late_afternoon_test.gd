extends SceneTree
## Checks the late afternoon test scene without a screen: everything in the picture is placed, the
## viewer walks on the ground, standing stones are solid, and the speed measurement finishes.
## Run: godot --headless --fixed-fps 60 --path . --script res://tests/late_afternoon_test.gd

var _failed := 0


func _initialize() -> void:
	_run()


func _run() -> void:
	var scene := (load("res://scenes/levels/late_afternoon_test.tscn") as PackedScene).instantiate()
	root.add_child(scene)
	await physics_frame
	var world: LateAfternoonWorld = scene.get_node("World")
	var viewer: CharacterBody3D = scene.get_node("Viewer")
	var tufts := 0
	for node in world.find_children("*", "MultiMeshInstance3D", true, false):
		tufts += (node as MultiMeshInstance3D).multimesh.instance_count
	_check("all plants placed (%d)" % tufts, tufts > 100000)
	_check("solid stones", world.find_children("*", "StaticBody3D", true, false).size() == 62)
	_check("starts on the ground", absf(viewer.position.y - world.height_at(viewer.position.x, viewer.position.z)) < 0.01)

	Input.action_press("move_forward")
	for i in 60:
		await physics_frame
	Input.action_release("move_forward")
	_check("walks forward (z %.2f)" % viewer.position.z, viewer.position.z < -1.0)
	for i in 300:   # straight into the traveller
		viewer.velocity = Vector3(viewer.position.direction_to(Vector3(0.5, 0.0, -6.2)) * 2.4)
		viewer.move_and_slide()
		await physics_frame
	_check("cannot walk through the traveller", Vector2(viewer.position.x - 0.5, viewer.position.z + 6.2).length() > 0.6)

	viewer.call("_measure")
	for i in 60 * 40:
		await process_frame
	_check("measures all three qualities", (viewer.get("_results") as Array).size() == 3)
	print("LATE AFTERNOON %s" % ("PASS" if _failed == 0 else "FAIL (%d)" % _failed))
	quit(_failed)


func _check(what: String, passed: bool) -> void:
	print("%s  %s" % ["ok  " if passed else "FAIL", what])
	if not passed:
		_failed += 1
