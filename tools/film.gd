extends SceneTree
## Films short, slow camera moves the way the game draws them and measures two things. Needs a real graphics card.
##   DIR=<folder> godot --path . --script res://tools/film.gd
##   MODE   flicker (default), turn (pictures all around the player, to see if shadows stay) or speed
##   SIZE   1920x1080.   Q  quality 0 to 2 (default 2).   PLAIN=1  without the smoothing over time, to compare
## Flicker is how much a pixel jumps back and forth between three frames in a row; smooth movement counts as almost nothing.

## name, hour, camera from, camera to, looks at. y counts from the ground at that spot.
const MOVES := [
	["ring_day", 0, Vector3(-6.2, 2.1, -27.5), Vector3(-5.7, 2.1, -29.0), Vector3(-6.4, 2.45, -42.1)],
	["ring_night", 2, Vector3(-6.2, 2.1, -27.5), Vector3(-5.7, 2.1, -29.0), Vector3(-6.4, 2.45, -42.1)],
	["village_evening", 1, Vector3(6, 3.2, 78), Vector3(5, 3.2, 76.5), Vector3(2, 1.2, 60)],
	["village_night", 2, Vector3(6, 3.2, 78), Vector3(5, 3.2, 76.5), Vector3(2, 1.2, 60)],
	["stream_day", 0, Vector3(22, 3.0, 30), Vector3(22.8, 3.0, 28.5), Vector3(40, 1.0, 12)],
	["valley_evening", 1, Vector3(-51, 3.0, 18), Vector3(-49.5, 3.0, 18), Vector3(0, 2.0, 0)],
]
const STEPS := 90

var _world: Node
var _look: ValleyLook
var _camera := Camera3D.new()
var _dir := ""


func _init() -> void:
	_run()


func _run() -> void:
	var size := _env("SIZE", "1920x1080").split("x")
	_dir = _env("DIR", ".")
	DirAccess.make_dir_recursive_absolute(_dir)
	await process_frame
	root.mode = Window.MODE_WINDOWED
	root.size = Vector2i(int(size[0]), int(size[1]))
	var level := (load("res://scenes/levels/first_valley.tscn") as PackedScene).instantiate()
	root.add_child(level)
	await physics_frame
	await physics_frame
	_world = level.get_node("World")
	for layer: String in ["HUD", "StoryUI"]:
		(level.get_node(layer) as CanvasLayer).visible = false
	level.get_node("Brute").set_physics_process(false)
	for node in root.find_children("*", "", true, false):   # the pause menu opens whenever the window loses the focus
		if node is PauseMenu:
			node.queue_free()
	_look = get_first_node_in_group("valley_look") as ValleyLook
	_look.set_quality(int(_env("Q", "2")))
	if _env("PLAIN", "0") == "1":
		root.scaling_3d_mode = Viewport.SCALING_3D_MODE_BILINEAR
		root.scaling_3d_scale = 1.0
	_camera.far = 6000.0
	_camera.fov = 52.0
	root.add_child(_camera)
	_camera.make_current()
	print("card ", RenderingServer.get_video_adapter_name(), "  size ", root.size, "  drawn at ", root.scaling_3d_scale, "  smoothing ", root.scaling_3d_mode)
	match _env("MODE", "flicker"):
		"speed": await _speed()
		"turn": await _turn()
		_: await _flicker()
	quit()


func _place(move: Array, t: float) -> void:
	var from: Vector3 = move[2].lerp(move[3], t)
	var to: Vector3 = move[4]
	from.y += lerpf(_world.height(move[2].x, move[2].z), _world.height(move[3].x, move[3].z), t)
	to.y += _world.height(to.x, to.z)
	_camera.look_at_from_position(from, to)


func _flicker() -> void:
	for move: Array in MOVES:
		_look.set_hour(move[1])
		var last: Array[PackedByteArray] = []
		var sum := 0.0
		var jumpy := 0
		var count := 0
		var shape := Vector2i.ZERO
		var worst := PackedByteArray()
		for step in STEPS:
			_place(move, float(step) / STEPS)
			await process_frame
			if step < STEPS - 8:
				continue
			await RenderingServer.frame_post_draw
			var picture := root.get_texture().get_image()
			if step == STEPS - 1:
				picture.save_png(_dir.path_join(move[0] + ".png"))
			picture = picture.get_region(Rect2i(picture.get_width() / 5, picture.get_height() * 3 / 10, picture.get_width() * 3 / 5, picture.get_height() / 2))
			picture.convert(Image.FORMAT_L8)
			shape = picture.get_size()
			last.append(picture.get_data())
			if last.size() < 3:
				continue
			var a := last[-3]
			var b := last[-2]
			var c := last[-1]
			if worst.is_empty():
				worst.resize(a.size())
			for i in a.size():
				var jump := absi(a[i] - 2 * b[i] + c[i])
				sum += jump
				if jump > 40:
					jumpy += 1
				worst[i] = maxi(worst[i], mini(jump * 3, 255))
			count += a.size()
		Image.create_from_data(shape.x, shape.y, false, Image.FORMAT_L8, worst).save_png(_dir.path_join(move[0] + "_flicker.png"))
		print("flicker %-16s average %.2f   jumping pixels %.2f %%" % [move[0], sum / count, 100.0 * jumpy / count])


func _turn() -> void:
	for move: Array in MOVES:
		_look.set_hour(move[1])
		for k in 6:
			var eye: Vector3 = move[2]
			eye.y += _world.height(eye.x, eye.z)
			for i in 20:
				_camera.look_at_from_position(eye, eye + Vector3(sin(k * TAU / 6 + i * 0.003), -0.12, cos(k * TAU / 6 + i * 0.003)))
				await process_frame
			await RenderingServer.frame_post_draw
			var picture := root.get_texture().get_image()
			picture.resize(960, 540)
			picture.save_png(_dir.path_join("%s_%d.png" % [move[0], k]))
	print("turned")


func _speed() -> void:
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	Engine.max_fps = 0
	for quality in [2, 1, 0]:
		_look.set_quality(quality)
		for move: Array in MOVES:
			_look.set_hour(move[1])
			var times := PackedFloat32Array()
			var before := 0
			for step in 420:
				_place(move, float(step) / 420)
				await process_frame
				var now := Time.get_ticks_usec()
				if step > 120:
					times.append((now - before) / 1000.0)
				before = now
			times.sort()
			var total := 0.0
			for t in times:
				total += t
			print("speed %s %-16s average %.0f   slowest moments %.0f frames per second" % [["Low", "Medium", "High"][quality], move[0], times.size() * 1000.0 / total, 1000.0 / times[int(times.size() * 0.99)]])


func _env(key: String, fallback: String) -> String:
	return OS.get_environment(key) if OS.has_environment(key) else fallback
