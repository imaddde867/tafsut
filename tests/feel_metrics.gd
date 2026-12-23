extends SceneTree
## Feel regression harness. Prints frame-exact numbers for movement, combo timing, dodge,
## jump, hit stun, guard and camera, so refactors can prove the feel did not change.
## Run:  godot --headless --fixed-fps 60 --path . --script res://tests/feel_metrics.gd

var arena: Node
var hero: Node
var dummy: Node
var frame := 0


func _initialize() -> void:
	_run()


func phys(n: int) -> void:
	for i in n:
		await physics_frame
		frame += 1


func act(action: String, pressed := true) -> void:
	var e := InputEventAction.new()
	e.action = action
	e.pressed = pressed
	Input.parse_input_event(e)


func reset_scene() -> void:
	if arena:
		arena.queue_free()
		await phys(2)
	Engine.time_scale = 1.0
	arena = load("res://scenes/levels/arena.tscn").instantiate()
	root.add_child(arena)
	await phys(3)
	arena.get_node("Brute").queue_free()
	hero = arena.get_node("Hero")
	dummy = arena.get_node("Dummy")
	dummy.global_position = Vector3(0, 0, -1.5)
	dummy.reset_physics_interpolation()
	await phys(10)


func r(v: float) -> String:
	return "%.3f" % v


func _run() -> void:
	print("mouse_mode=", Input.mouse_mode)
	# A. Combo timing: frames (after the first click) on which the dummy took damage.
	for scenario in ["single", "buffered3", "recovery_click"]:
		await reset_scene()
		var hits: Array = []
		var last: int = dummy.health
		for f in 90:
			if f == 0:
				act("attack")
			if scenario == "buffered3" and (f == 3 or f == 9 or f == 14):
				act("attack")
			if scenario == "recovery_click" and f == 16:
				act("attack")
			await phys(1)
			act("attack", false)
			if dummy.health != last:
				hits.append("%d:%d" % [f, last - dummy.health])
				last = dummy.health
		print("A combo ", scenario, " hits=", hits, " stamina=", r(hero.stamina))

	# B. Run forward 30 frames, then release and coast 30.
	await reset_scene()
	dummy.global_position = Vector3(10, 0, 10)
	var p0: Vector3 = hero.global_position
	Input.action_press("move_forward")
	await phys(30)
	var p1: Vector3 = hero.global_position
	Input.action_release("move_forward")
	await phys(30)
	print("B run30=", r((p1 - p0).length()), " stop=", r((hero.global_position - p1).length()))

	# C. Dodge right: distance and i-frame frames.
	await reset_scene()
	dummy.global_position = Vector3(10, 0, 10)
	Input.action_press("move_right")
	await phys(1)
	p0 = hero.global_position
	act("dodge")
	var ifr: Array = []
	for f in 40:
		await phys(1)
		act("dodge", false)
		if hero.is_in_iframes():
			ifr.append(f)
	Input.action_release("move_right")
	print("C dodge dist=", r((hero.global_position - p0).length()), " iframes=", ifr.front(), "..", ifr.back(), " stamina=", r(hero.stamina))

	# D. Jump: apex and airtime (full press).
	await reset_scene()
	Input.action_press("jump")
	var apex := 0.0
	var air := 0
	for f in 60:
		await phys(1)
		apex = maxf(apex, hero.global_position.y)
		if hero.global_position.y > 0.001:
			air += 1
	Input.action_release("jump")
	print("D jump apex=", r(apex), " air_frames=", air)

	# E. Hit stun: frames until input moves the hero again; jump during stun must do nothing.
	await reset_scene()
	dummy.global_position = Vector3(10, 0, 10)
	hero.take_hit(HitData.make(5, Vector3.ZERO))
	Input.action_press("move_forward")
	Input.action_press("jump")
	var free_at := -1
	var max_y := 0.0
	var last_p: Vector3 = hero.global_position
	for f in 60:
		await phys(1)
		max_y = maxf(max_y, hero.global_position.y)
		if free_at < 0 and (hero.global_position - last_p).length() > 0.001:
			free_at = f
		last_p = hero.global_position
	Input.action_release("move_forward")
	Input.action_release("jump")
	print("E stun free_at=", free_at, " health=", hero.health)

	# F. Guard: perfect (raised 3 frames before) vs held (30 frames before).
	for hold in [3, 30]:
		await reset_scene()
		dummy.global_position = Vector3(10, 0, 10)
		Input.action_press("guard")
		await phys(hold)
		hero.take_hit(HitData.make(20, Vector3(0, 0, 3)))  # pushed toward +z = attacker in front (-z)
		await phys(1)
		Input.action_release("guard")
		print("F guard hold=", hold, " health=", hero.health, " stamina=", r(hero.stamina))

	# G. Camera: idle framing, after mouse look, and locked on.
	await reset_scene()
	await phys(30)
	var cam := root.get_viewport().get_camera_3d()
	print("G cam idle pos=", cam.global_position.snapped(Vector3.ONE * 0.001))
	if Input.mouse_mode == Input.MOUSE_MODE_CAPTURED:
		var mm := InputEventMouseMotion.new()
		mm.relative = Vector2(200, 50)
		mm.screen_relative = mm.relative
		Input.parse_input_event(mm)
		await phys(30)
		print("G cam look pos=", cam.global_position.snapped(Vector3.ONE * 0.001))
	act("lock_on")
	await phys(1)
	act("lock_on", false)
	await phys(60)
	print("G cam lock pos=", cam.global_position.snapped(Vector3.ONE * 0.001), " fov=", cam.fov)

	print("DONE")
	quit()
