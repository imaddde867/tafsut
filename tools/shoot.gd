extends SceneTree
## Takes a picture without anyone at the computer. Needs a screen, real or virtual (xvfb-run).
##   OUT=/tmp/a.png godot --path . --script res://tools/shoot.gd
## Settings are environment variables:
##   OUT    file to write
##   SHOW   models or scenes to look at on a small stage in the approved light, separated by commas.
##          Without it the game's own valley is shown.
##   CAM    x,y,z of the camera.  LOOK  x,y,z it looks at.  FOV  degrees, default 52
##          In the valley, y counts from the ground at that spot, and without CAM the game's camera is used.
##   HOUR   0 day, 1 late afternoon (default), 2 night.   Q  quality 0 to 2 (default 2)
##   HERO   x,z,turn: where the player stands (valley only).   FRAMES  to wait first, default 14
##   SIZE   1280x720

func _init() -> void:
	_run()


func _run() -> void:
	var size := _env("SIZE", "1280x720").split("x")
	await process_frame   # the project opens full screen first
	root.mode = Window.MODE_WINDOWED
	root.content_scale_mode = Window.CONTENT_SCALE_MODE_DISABLED
	root.size = Vector2i(int(size[0]), int(size[1]))
	RenderingServer.render_loop_enabled = false   # nothing is drawn until the first picture: without a graphics card that takes long
	var show := _env("SHOW", "")
	var world: Node = null
	if show.is_empty():
		var level := (load("res://scenes/levels/first_valley.tscn") as PackedScene).instantiate()
		root.add_child(level)
		await physics_frame
		await physics_frame
		world = level.get_node("World")
		var stand := _env("HERO", "").split_floats(",", false)
		if stand.size() >= 2:
			var hero := level.get_node("Hero") as Node3D
			hero.global_position = Vector3(stand[0], world.height(stand[0], stand[1]) + 0.05, stand[1])
			if stand.size() > 2:
				(hero.get_node("Pivot") as Node3D).rotation.y = deg_to_rad(stand[2])
				hero.camera_rig._target_yaw = deg_to_rad(stand[2])
				hero.camera_rig.rotation.y = deg_to_rad(stand[2])
			hero.reset_physics_interpolation()
	else:
		_stage(show.split(","))
	await process_frame
	var look := get_first_node_in_group("valley_look") as ValleyLook
	look.set_hour(int(_env("HOUR", "1")))
	look.set_quality(int(_env("Q", "2")))
	if _env("STILL", "1") == "1":   # a few frames are not enough for the game's own smoothing over time
		root.scaling_3d_mode = Viewport.SCALING_3D_MODE_BILINEAR
		root.scaling_3d_scale = 1.0
		root.msaa_3d = Viewport.MSAA_4X
	var from := _env("CAM", "").split_floats(",", false)
	if from.size() == 3:
		var to := _env("LOOK", "0,1,0").split_floats(",", false)
		var eye := Vector3(from[0], from[1], from[2])
		var target := Vector3(to[0], to[1], to[2])
		if world:
			eye.y += world.height(eye.x, eye.z)
			target.y += world.height(target.x, target.z)
		var camera := Camera3D.new()
		camera.fov = float(_env("FOV", "52"))
		camera.far = 6000.0
		root.add_child(camera)
		camera.look_at_from_position(eye, target)
		camera.make_current()
	if world and _env("HUD", "1") == "0":
		for layer: String in ["HUD", "StoryUI"]:
			(root.get_node("FirstValley/" + layer) as CanvasLayer).visible = false
		root.get_node("FirstValley/Brute").set_physics_process(false)   # stands where he waits, without a health bar
	if not _env("SHOTS", "").is_empty():
		await _tour(_env("SHOTS", ""), world)
		quit()
		return
	RenderingServer.render_loop_enabled = true
	for i in int(_env("FRAMES", "14")):
		await process_frame
	await _save(_env("OUT", "shot.png"))
	quit()


## Many pictures in one go, because opening the valley takes much longer than drawing it once more:
## SHOTS="file.png|camera x,y,z|looks at x,y,z|hour|field of view; ..."   Leave out the camera for the game's own.
func _tour(shots: String, world: Node) -> void:
	var look := get_first_node_in_group("valley_look") as ValleyLook
	var own := root.get_camera_3d()
	var camera := Camera3D.new()
	camera.far = 6000.0
	root.add_child(camera)
	for shot in shots.split(";", false):
		var part := shot.strip_edges().split("|")
		if part.size() > 3 and int(part[3]) != look.hour:
			look.set_hour(int(part[3]))
		if part.size() > 2:
			var from := part[1].split_floats(",")
			var to := part[2].split_floats(",")
			camera.fov = float(part[4]) if part.size() > 4 else 60.0
			camera.look_at_from_position(Vector3(from[0], from[1] + world.height(from[0], from[2]), from[2]), Vector3(to[0], to[1] + world.height(to[0], to[2]), to[2]))
			camera.reset_physics_interpolation()
			camera.make_current()
		else:
			own.make_current()
		RenderingServer.render_loop_enabled = true
		for i in int(_env("FRAMES", "4")):
			await process_frame
		await _save(part[0])


func _save(file: String) -> void:
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png(file)
	var shadows := root.get_render_info(Viewport.RENDER_INFO_TYPE_SHADOW, Viewport.RENDER_INFO_PRIMITIVES_IN_FRAME)
	print("shot ", file, "  in shadows ", shadows, "  triangles ", RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_PRIMITIVES_IN_FRAME),
			"  draws ", RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME))


## Bare ground, the approved light, and the things side by side.
func _stage(files: PackedStringArray) -> void:
	root.add_child(ValleyLook.new())
	var ground := MeshInstance3D.new()
	var plane := PlaneMesh.new()
	plane.size = Vector2(200, 200)
	ground.mesh = plane
	var soil := StandardMaterial3D.new()
	soil.albedo_texture = load("res://assets/textures/late_afternoon_test/path_albedo.jpg")
	soil.uv1_scale = Vector3(84, 84, 1)
	soil.roughness = 0.95
	ground.material_override = soil
	ground.position.y = 0.0
	root.add_child(ground)
	for i in files.size():
		var thing := (load(files[i]) as PackedScene).instantiate() as Node3D
		thing.position.x = (i - (files.size() - 1) * 0.5) * float(_env("GAP", "2"))
		root.add_child(thing)


func _env(key: String, fallback: String) -> String:
	return OS.get_environment(key) if OS.has_environment(key) else fallback
