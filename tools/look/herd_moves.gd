extends SceneTree
## A strip of pictures of the animals that keep their distance. Needs a screen (xvfb-run).
##   OUT=/tmp/herd.png WHAT=elephants CAM=9,1.5,-2 HOUR=0 xvfb-run godot --fixed-fps 60 --path . --script res://tools/look/herd_moves.gd
## WHAT is a script name in scripts/world, CAM is seen from the first animal, NTH picks another one.


func _init() -> void:
	_run()


func _run() -> void:
	var size := Vector2i(int(_env("W", "640")), int(_env("H", "480")))
	await process_frame
	root.mode = Window.MODE_WINDOWED
	root.content_scale_mode = Window.CONTENT_SCALE_MODE_DISABLED
	root.size = size
	var look := ValleyLook.new()
	root.add_child(look)
	await process_frame
	look.set_hour(int(_env("HOUR", "0")))
	look.set_quality(int(_env("Q", "1")))
	var ground := MeshInstance3D.new()
	ground.mesh = PlaneMesh.new()
	(ground.mesh as PlaneMesh).size = Vector2(300, 300)
	var soil := StandardMaterial3D.new()
	soil.albedo_texture = load("res://assets/textures/late_afternoon_test/path_albedo.jpg")
	soil.uv1_scale = Vector3(120, 120, 1)
	ground.material_override = soil
	root.add_child(ground)
	var camera := Camera3D.new()
	camera.fov = float(_env("FOV", "36"))
	root.add_child(camera)
	camera.make_current()
	var herd := Node3D.new()
	herd.set_script(load("res://scripts/world/%s.gd" % _env("WHAT", "elephants")))
	root.add_child(herd)
	var from := _env("CAM", "9,1.5,-2").split_floats(",")
	var up := float(_env("UP", "1.2"))
	RenderingServer.render_loop_enabled = false
	for i in int(_env("WAIT", "120")):
		await process_frame
	var shots: Array[Image] = []
	var one := herd.get_child(int(_env("NTH", "0"))) as Node3D
	for k in int(_env("COUNT", "6")):
		for i in int(_env("GAP", "24")):
			await process_frame
		var at := one.global_position
		camera.look_at_from_position(at + Vector3(from[0], from[1], from[2]).rotated(Vector3.UP, one.rotation.y), at + Vector3(0, up, 0))
		RenderingServer.render_loop_enabled = true
		await process_frame
		await process_frame
		await RenderingServer.frame_post_draw
		shots.append(root.get_texture().get_image())
		RenderingServer.render_loop_enabled = false
	RenderingServer.render_loop_enabled = true
	var columns := int(_env("COLS", "3"))
	var sheet := Image.create_empty(size.x * columns, size.y * ceili(shots.size() / float(columns)), false, Image.FORMAT_RGB8)
	for i in shots.size():
		shots[i].convert(Image.FORMAT_RGB8)
		sheet.blit_rect(shots[i], Rect2i(Vector2i.ZERO, size), Vector2i(i % columns * size.x, i / columns * size.y))
	sheet.save_png(_env("OUT", "/tmp/herd.png"))
	print("saved")
	quit()


func _env(key: String, otherwise: String) -> String:
	var v := OS.get_environment(key)
	return otherwise if v.is_empty() else v
