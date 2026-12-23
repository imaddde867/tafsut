extends SceneTree
## Checks the Tamza's threshing floor level: nobody can leave the floor, the Brute always
## reaches the hero wherever they stand, the camera keeps its approved framing, and real
## fights come out as intended (masher loses, skilled player wins).
## Run:  godot --headless --fixed-fps 60 --path . --script res://tests/tamza_floor.gd

const LEVEL := "res://scenes/levels/tamza_floor.tscn"

var level: Node
var hero: Hero
var brute: Brute
var fails := 0


func _initialize() -> void:
	_run()


func phys(n: int) -> void:
	for i in n:
		await physics_frame


func check(title: String, ok: bool, detail := "") -> void:
	print(("PASS " if ok else "FAIL ") + title + ("" if ok else "  " + detail))
	fails += int(not ok)


func act(action: String, pressed := true) -> void:
	var e := InputEventAction.new()
	e.action = action
	e.pressed = pressed
	Input.parse_input_event(e)


func fresh() -> void:
	if level:
		level.queue_free()
		await phys(2)
	Engine.time_scale = 1.0
	for a in ["move_forward", "move_right", "guard", "jump"]:
		Input.action_release(a)
	level = load(LEVEL).instantiate()
	root.add_child(level)
	await phys(3)
	hero = level.get_node("Hero")
	brute = level.get_node("Brute")


func place(body: Node3D, pos: Vector3) -> void:
	body.global_position = pos
	body.reset_physics_interpolation()


func flat_radius(body: Node3D) -> float:
	return Vector2(body.global_position.x, body.global_position.z).length()


func face(yaw: float) -> void:
	hero.camera_rig._target_yaw = yaw
	hero.camera_rig.rotation.y = yaw


func _run() -> void:
	# 1. Run, jump and dodge outward in 24 directions: the hero must stay in, on the floor.
	await fresh()
	brute.aggro_range = 0.0
	place(brute, Vector3(0, 0, 4))
	var worst := 0.0
	var nearest := INF
	var lowest := 0.0
	for i in 24:
		var yaw := TAU * i / 24
		place(hero, Vector3(-sin(yaw), 0, -cos(yaw)) * 9.0)
		hero.velocity = Vector3.ZERO
		hero.stamina = hero.max_stamina
		face(yaw)
		Input.action_press("move_forward")
		for f in 80:
			if f == 24 or f == 60:
				Input.action_press("jump")
			elif f == 40:
				Input.action_release("jump")
				act("dodge")
			await phys(1)
			act("dodge", false)
			worst = maxf(worst, flat_radius(hero))
			lowest = minf(lowest, hero.global_position.y)
		Input.action_release("jump")
		nearest = minf(nearest, flat_radius(hero))
	Input.action_release("move_forward")
	check("hero stays on the floor", worst < 11.6 and lowest > -0.05, "radius=%.2f y=%.2f" % [worst, lowest])
	check("hero can reach the whole floor", nearest > 11.1, "stopped at %.2f" % nearest)

	# 2. The Brute walks to the hero from the far side, for 16 spots against the wall.
	var slowest := 0.0
	var stuck := []
	for i in 16:
		await fresh()
		brute.moveset = [] as Array[AttackData]  # movement only
		brute.aggro_range = 40.0
		var dir := Vector3(sin(TAU * i / 16), 0, cos(TAU * i / 16))
		place(hero, dir * 11.0)
		place(brute, dir.rotated(Vector3.UP, 2.2) * 11.0)
		var t := 0
		while t < 480 and brute.global_position.distance_to(hero.global_position) > 1.3:
			await phys(1)
			t += 1
		if t >= 480:
			stuck.append(i)
		slowest = maxf(slowest, t / 60.0)
	check("brute reaches the hero everywhere", stuck.is_empty(), "stuck at spots %s" % [stuck])
	print("     slowest walk across: %.1f s" % slowest)

	# 3. Camera: approved framing in the open, and never closer than it was by a wall in the old arena.
	await fresh()
	brute.aggro_range = 0.0
	place(hero, Vector3.ZERO)
	face(0.0)
	await phys(60)
	var rig := hero.camera_rig
	check("camera framing unchanged", rig.camera.position.is_equal_approx(Vector3(0.15, 0, 2.8)) and rig.camera.fov == 52.0,
		"pos=%s" % rig.camera.position)
	var squeezed := []
	var tightest := 9.0
	rig.camera_distance = rig.lock_distance  # test the longer lock-on arm, the stricter case
	for i in 72:  # back against the edge, looking at the center: the camera sits beyond the wall
		var yaw := TAU * i / 72
		place(hero, Vector3(sin(yaw), 0, cos(yaw)) * 11.2)
		face(yaw)
		await phys(45)
		var d := rig.camera.position.length()
		tightest = minf(tightest, d)
		if d < 3.3:
			squeezed.append("%d:%.1f" % [i * 5, d])
	check("camera has room at the edge", tightest > 2.0, "tightest=%.2f" % tightest)
	print("     camera pulled in at (degrees from south, distance): ", squeezed)

	# 4. Whole fights on the real floor.
	for bot in ["masher", "skilled"]:
		var wins := 0
		for i in 4:
			seed(1000 + i)
			wins += int(await _fight(bot))
		check("%s bot %d/4" % [bot, wins], wins == (0 if bot == "masher" else 4))
	print("TAMZA FLOOR ", "OK" if fails == 0 else "%d FAILED" % fails)
	quit(fails)


## Same bots as balance_bots.gd.
func _fight(bot: String) -> bool:
	await fresh()
	var died := [false]
	hero.died.connect(func() -> void: died[0] = true)
	var guarding := false
	var cooldown := 0
	for f in 60 * 120:
		await phys(1)
		for a in ["attack", "dodge", "lock_on"]:
			act(a, false)
		if died[0]:
			return false
		if brute.health <= 0:
			return true
		var dist := Vector2(brute.global_position.x - hero.global_position.x, brute.global_position.z - hero.global_position.z).length()
		if not hero.camera_rig.is_locked() and f % 20 == 5:
			act("lock_on")
		if dist > 1.9:
			Input.action_press("move_forward")
		else:
			Input.action_release("move_forward")
		cooldown -= 1
		if bot == "masher":
			if f % 8 == 0:
				act("attack")
			continue
		if brute.is_groggy():
			if cooldown <= 0:
				act("attack")
				cooldown = 20
			continue
		if brute.state == Brute.State.WINDUP and brute.time_to_strike() <= 0.11:
			if brute.current_attack_unblockable():
				if cooldown <= 0:
					Input.action_press("move_right")
					act("dodge")
					cooldown = 30
			elif not guarding:
				Input.action_press("guard")
				guarding = true
		elif guarding and brute.state != Brute.State.WINDUP and brute.state != Brute.State.ATTACK:
			Input.action_release("guard")
			guarding = false
		if cooldown == 0:
			Input.action_release("move_right")
		if brute.state == Brute.State.RECOVER and not guarding and cooldown <= 0 and dist < 2.6 and hero.stamina > 30.0:
			act("attack")
			cooldown = 12
	return false
