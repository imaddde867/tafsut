extends SceneTree
## Pictures of the giant in all his moves, side by side in one image. Needs a screen (xvfb-run).
##   OUT=/tmp/moves.png HOUR=1 CAM=2.6,1.6,-3.4 xvfb-run godot --path . --script res://tools/look/giant_moves.gd
## GLOW=0 hides the warning glow, SIZE is one picture's width in points.
## CAM is seen from the giant, who looks along -z.  POSES picks some, for example "slam:up,slam:hit,dead".

const ALL := "idle,walk:0.0,walk:0.3,slam:up,slam:hit,delayed_slam:up,sweep_combo:up,sweep_combo:hit,sweep_combo:up2,sweep_combo:hit2,jab:up,jab:hit,charge:up,charge:hit,groggy,down,dead,flash"


func _init() -> void:
	_run()


func _run() -> void:
	var size := Vector2i.ONE * int(_env("SIZE", "480"))
	await process_frame
	root.mode = Window.MODE_WINDOWED
	root.content_scale_mode = Window.CONTENT_SCALE_MODE_DISABLED
	root.size = size
	var look := ValleyLook.new()
	root.add_child(look)
	await process_frame
	look.set_hour(int(_env("HOUR", "1")))
	look.set_quality(int(_env("Q", "1")))
	var ground := MeshInstance3D.new()
	ground.mesh = PlaneMesh.new()
	(ground.mesh as PlaneMesh).size = Vector2(300, 300)
	var soil := StandardMaterial3D.new()
	soil.albedo_texture = load("res://assets/textures/late_afternoon_test/path_albedo.jpg")
	soil.uv1_scale = Vector3(120, 120, 1)
	ground.material_override = soil
	root.add_child(ground)
	var floor_body := StaticBody3D.new()
	var shape := CollisionShape3D.new()
	shape.shape = WorldBoundaryShape3D.new()
	floor_body.add_child(shape)
	root.add_child(floor_body)
	var camera := Camera3D.new()
	camera.fov = float(_env("FOV", "46"))
	root.add_child(camera)
	var giant := (load("res://scenes/enemies/brute.tscn") as PackedScene).instantiate() as Brute
	root.add_child(giant)
	giant.timing_jitter = 0.0
	giant.follow_up_chance = 0.0
	for label in giant.find_children("*", "Label3D", true, false):
		(label as Label3D).transparency = 1.0
	var from := _env("CAM", "2.6,1.6,-3.4").split_floats(",")
	var shots: Array[Image] = []
	for pose in _env("POSES", ALL).split(","):
		giant._respawn()
		giant.pivot.rotation = Vector3.ZERO
		giant.visual.rotation = Vector3.ZERO
		RenderingServer.render_loop_enabled = false
		giant.velocity = Vector3.ZERO
		await _wait(30)
		var bits := pose.split(":")
		var part := bits[1] if bits.size() > 1 else ""
		match bits[0]:
			"idle":
				pass
			"walk":
				giant.set_physics_process(false)
				giant.velocity = Vector3(0, 0, -giant.move_speed * float(_env("PACE", "1")))
				await _wait(40 + int(float(part) * 60.0))
			"groggy":
				giant._enter(Brute.State.GROGGY)
				await _wait(50)
			"down":
				giant._enter(Brute.State.DOWN)
				await _wait(40)
			"dead":
				giant._die()
				await _wait(80)
			"flash":
				giant._flash()
				await _wait(1)
			_:
				giant._start_attack(load("res://resources/attacks/brute/%s.tres" % bits[0]))
				var second := part.ends_with("2")
				while (part.begins_with("up") and not (giant.state == Brute.State.WINDUP and giant._timer < 0.05 and giant._hit_index == int(second))) \
						or (part.begins_with("hit") and not (giant.state == Brute.State.ATTACK and giant._hit_index == int(second))):
					await physics_frame
				if part.begins_with("hit"):
					await _wait(5)
		if _env("GLOW", "1") == "0":
			giant._skin.emission_enabled = false
			for i in 3:
				await process_frame
		RenderingServer.render_loop_enabled = true
		paused = true   # hold the pose while the picture settles
		var here := giant.global_position
		camera.look_at_from_position(here + Vector3(from[0], from[1], from[2]), here + Vector3(0, 1.15, 0))
		camera.make_current()
		for i in 4:
			await process_frame
		await RenderingServer.frame_post_draw
		shots.append(root.get_texture().get_image())
		paused = false
		giant.set_physics_process(true)
	var cols := mini(int(_env("COLS", "6")), shots.size())
	var sheet := Image.create(cols * size.x, ceili(shots.size() / float(cols)) * size.y, false, shots[0].get_format())
	for i in shots.size():
		sheet.blit_rect(shots[i], Rect2i(Vector2i.ZERO, size), Vector2i(i % cols, i / cols) * size)
	sheet.save_png(_env("OUT", "moves.png"))
	print("saved ", shots.size(), " poses")
	quit()


func _wait(frames: int) -> void:
	for i in frames:
		await physics_frame


func _env(key: String, fallback: String) -> String:
	return OS.get_environment(key) if OS.has_environment(key) else fallback
