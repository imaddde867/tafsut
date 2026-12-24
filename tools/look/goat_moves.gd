extends SceneTree
## A strip of pictures of the goat walking, trotting, running, eating and looking up. Needs a screen (xvfb-run).
##   OUT=/tmp/goat.png KIND=white HOUR=0 DO=walk,flee,run,graze,look xvfb-run godot --fixed-fps 60 --path . --script res://tools/look/goat_moves.gd
## Also prints how far any foot moved while it stood on the ground (should be nothing).


func _init() -> void:
	_run()


func _run() -> void:
	var size := Vector2i(int(_env("W", "420")), int(_env("H", "360")))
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
	camera.fov = 40.0
	root.add_child(camera)
	camera.make_current()
	var hero := Node3D.new()
	hero.add_to_group("player")
	root.add_child(hero)
	var goat := Goat.new()
	var model := (load("res://assets/models/valley/animals/goat_%s.glb" % _env("KIND", "white")) as PackedScene).instantiate()
	model.name = "Model"
	goat.add_child(model)
	root.add_child(goat)
	var from := _env("CAM", "2.6,0.7,-0.3").split_floats(",")
	var shots: Array[Image] = []
	var worst := 0.0
	for what in _env("DO", "walk,flee,run,graze,look").split(","):
		goat.global_position = Vector3.ZERO
		goat.rotation = Vector3.ZERO
		goat._speed = 0.0
		hero.global_position = Vector3(0, 0, 60)
		goat.mood = Goat.Mood.WALK
		goat._goal = Vector3(0, 0, -80)
		var wait := 90
		var gap := 7
		match what:
			"flee":
				goat.mood = Goat.Mood.FLEE
				gap = 4
			"run":
				goat.mood = Goat.Mood.FOLLOW
				hero.global_position = Vector3(0, 0, -200)
				gap = 3
			"graze":
				goat.mood = Goat.Mood.GRAZE
				goat._timer = 99.0
				goat._glance = 99.0
				wait = 200
				gap = 20
			"look":
				goat.mood = Goat.Mood.STAY
				hero.global_position = Vector3(3, 0, -5)
				gap = 20
		RenderingServer.render_loop_enabled = false
		for i in wait:
			await process_frame
		for k in 6:
			for i in gap:
				var feet: Array[Vector3] = []
				for leg in goat._rig._legs:
					feet.append(leg.foot if leg.swing < 0.0 else Vector3.INF)
				await process_frame
				for n in 4:
					var leg := goat._rig._legs[n]
					if feet[n] != Vector3.INF and leg.swing < 0.0:
						worst = maxf(worst, feet[n].distance_to(leg.foot))
			var at := goat.global_position
			var yaw := goat.rotation.y if what != "look" else 0.0
			camera.look_at_from_position(at + Vector3(from[0], from[1], from[2]).rotated(Vector3.UP, yaw), at + Vector3(0, 0.5, 0))
			RenderingServer.render_loop_enabled = true
			await process_frame
			await process_frame
			await RenderingServer.frame_post_draw
			shots.append(root.get_texture().get_image())
			RenderingServer.render_loop_enabled = false
		RenderingServer.render_loop_enabled = true
	var sheet := Image.create_empty(size.x * 6, size.y * int(ceil(shots.size() / 6.0)), false, Image.FORMAT_RGB8)
	for i in shots.size():
		shots[i].convert(Image.FORMAT_RGB8)
		sheet.blit_rect(shots[i], Rect2i(Vector2i.ZERO, size), Vector2i(i % 6 * size.x, i / 6 * size.y))
	sheet.save_png(_env("OUT", "/tmp/goat.png"))
	print("saved. largest slip of a standing foot: %.4f m" % worst)
	quit()


func _env(key: String, otherwise: String) -> String:
	var v := OS.get_environment(key)
	return otherwise if v.is_empty() else v
