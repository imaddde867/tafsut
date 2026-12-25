extends SceneTree
## Sprinting: speed, stamina, how it ends, and that it can neither leave a level nor replace dodging.
## Run:  godot --headless --fixed-fps 60 --path . --script res://tests/sprint.gd -- [rules strafe valley floor]
## The parts are independent, so they can run side by side. No names = all of them.

var level: Node
var hero: Hero
var brute: Brute
var fails := 0


func _initialize() -> void:
	_run()


func _run() -> void:
	var parts := OS.get_cmdline_user_args()
	for part: String in ["rules", "strafe", "valley", "floor"]:
		if parts.is_empty() or part in parts:
			print("-- ", part)
			await call("_" + part)
	print("SPRINT ", "OK" if fails == 0 else "%d FAILED" % fails)
	quit(fails)


# --- Helpers ------------------------------------------------------------------------------

func phys(n: int) -> void:
	for i in n:
		await physics_frame


func check(title: String, ok: bool, detail := "") -> void:
	print(("PASS " if ok else "FAIL ") + title + "  " + detail)
	fails += int(not ok)


func act(action: String) -> void:
	for pressed: bool in [true, false]:
		var e := InputEventAction.new()
		e.action = action
		e.pressed = pressed
		Input.parse_input_event(e)


## Clicks the left stick, like a gamepad does.
func click_stick() -> void:
	for pressed: bool in [true, false]:
		var e := InputEventJoypadButton.new()
		e.button_index = JOY_BUTTON_LEFT_STICK
		e.pressed = pressed
		Input.parse_input_event(e)
		await phys(2)


func fresh(path := "res://scenes/levels/arena.tscn") -> void:
	if level:
		level.queue_free()
		await phys(2)
	Engine.time_scale = 1.0
	for a: String in ["move_forward", "move_right", "guard", "jump", "sprint"]:
		Input.action_release(a)
	level = (load(path) as PackedScene).instantiate()
	root.add_child(level)
	await phys(5)
	hero = level.get_node("Hero")
	brute = level.get_node("Brute")
	brute.aggro_range = 0.0


func place(body: CharacterBody3D, at: Vector3) -> void:
	body.global_position = at
	body.velocity = Vector3.ZERO
	body.reset_physics_interpolation()


func face(yaw: float) -> void:
	hero.camera_rig._target_yaw = yaw
	hero.camera_rig.rotation.y = yaw


func speed() -> float:
	return Vector2(hero.velocity.x, hero.velocity.z).length()


## A long clear run ahead (toward -z), the Brute far behind and not interested.
func runway() -> void:
	await fresh()
	place(hero, Vector3(-12, 0, 13))
	place(brute, Vector3(12, 0, 13))
	face(0.0)
	await phys(5)


# --- Parts --------------------------------------------------------------------------------

func _rules() -> void:
	await runway()
	Input.action_press("move_forward")
	await phys(30)
	var run := speed()
	Input.action_press("sprint")
	await phys(30)
	check("sprint is faster than running", is_equal_approx(run, 5.0) and is_equal_approx(speed(), hero.sprint_speed), "%.2f -> %.2f m/s" % [run, speed()])
	check("exploring costs no stamina", hero.stamina == hero.max_stamina)
	Input.action_release("sprint")
	await phys(20)
	check("letting go returns to the run", is_equal_approx(speed(), 5.0), "%.2f m/s" % speed())

	await runway()
	Input.action_press("sprint")
	await phys(20)
	check("sprint alone does not move you", speed() < 0.01 and not hero.is_sprinting())

	await runway()
	Input.action_press("move_forward")
	Input.action_press("sprint")
	await phys(30)
	Input.action_press("jump")
	await phys(3)
	check("a jump keeps the speed", not hero.is_on_floor() and hero.is_sprinting() and speed() > 7.0, "%.2f m/s" % speed())
	Input.action_release("jump")

	var rolls: Array[float] = []
	var ended := false
	for sprinting: bool in [false, true]:
		await runway()
		Input.action_press("move_forward")
		if sprinting:
			Input.action_press("sprint")
		await phys(40)
		act("dodge")
		while hero.state != Hero.State.DODGE:
			await phys(1)
		var from := hero.global_position
		ended = not hero.is_sprinting()
		while hero.state == Hero.State.DODGE:
			await phys(1)
		rolls.append(hero.global_position.distance_to(from))
		await phys(10)
	check("a roll is the same roll, and the sprint goes on after it", ended and absf(rolls[0] - rolls[1]) < 0.05 and hero.is_sprinting(), "%.2f m, %.2f m" % [rolls[0], rolls[1]])
	act("attack")
	await phys(3)
	check("attacking ends the sprint", hero.state == Hero.State.ATTACK and not hero.is_sprinting())

	await runway()
	Input.action_press("move_forward")
	Input.action_press("sprint")
	await phys(30)
	Input.action_press("guard")
	await phys(20)
	check("guarding ends the sprint", hero.state == Hero.State.GUARD and is_equal_approx(speed(), 2.5), "%.2f m/s" % speed())
	Input.action_release("guard")
	await phys(5)
	hero.take_hit(HitData.make(5, Vector3.ZERO))
	await phys(2)
	check("a hit ends the sprint", hero.state == Hero.State.STUN and not hero.is_sprinting())

	# Gamepad: click once, let the stick go to stop.
	await runway()
	Input.action_press("move_forward")
	await click_stick()
	await phys(20)
	var on := hero.is_sprinting()
	Input.action_release("move_forward")
	await phys(3)
	Input.action_press("move_forward")
	await phys(20)
	check("gamepad: one click sprints until the stick is let go", on and not hero.is_sprinting())
	await click_stick()
	await phys(5)
	on = hero.is_sprinting()
	await click_stick()
	await phys(5)
	check("gamepad: a second click stops", on and not hero.is_sprinting())

	# With an enemy after you it costs stamina, and running dry ends it.
	await runway()
	brute.aggro_range = 100.0
	brute.move_speed = 0.0
	brute.moveset = [] as Array[AttackData]
	await phys(5)
	Input.action_press("move_forward")
	Input.action_press("sprint")
	await phys(60)
	check("hunted: sprinting costs stamina", absf(hero.max_stamina - hero.stamina - hero.sprint_drain) < 1.0, "%.1f left after 1 s" % hero.stamina)
	hero.stamina = 1.0
	await phys(10)
	var winded := not hero.is_sprinting() and hero.stamina == 0.0
	await phys(60)
	check("out of breath: no more sprint until you press again", winded and not hero.is_sprinting() and hero.stamina > 0.0)
	Input.action_release("sprint")
	await phys(60)
	place(hero, Vector3(-12, 0, 13))
	Input.action_press("sprint")
	await phys(5)
	check("breath back: sprint again", hero.is_sprinting())

	# Close to an enemy that is after you: away yes, around it no.
	for away: bool in [true, false]:
		await fresh()
		brute.aggro_range = 100.0
		brute.move_speed = 0.0
		brute.moveset = [] as Array[AttackData]
		place(hero, Vector3(0, 0, 2))
		place(brute, Vector3.ZERO)
		face(PI if away else PI * 0.5)  # looking south (away) or west (sideways)
		await phys(5)
		Input.action_press("move_forward")
		Input.action_press("sprint")
		await phys(8)
		check("up close: sprint %s" % ("away works" if away else "sideways does not"), hero.is_sprinting() == away)

	# Locked on: run where you steer, then face the enemy again. The camera stays on the enemy.
	await fresh()
	place(hero, Vector3(0, 0, 6))
	place(brute, Vector3(0, 0, -2))
	face(0.0)
	await phys(20)
	act("lock_on")
	await phys(20)
	Input.action_press("move_right")
	Input.action_press("sprint")
	await phys(25)
	var along := hero._facing().dot(Vector3(hero.velocity.x, 0, hero.velocity.z).normalized())
	var locked := hero.camera_rig.is_locked()
	Input.action_release("sprint")
	await phys(40)
	var at_enemy := hero._facing().dot(hero._to_target().normalized()) if locked else 0.0
	check("locked on: body turns to the run and back to the enemy", locked and along > 0.9 and at_enemy > 0.9, "%.2f %.2f" % [along, at_enemy])


## Circling the giant must never be a safe answer, at any speed: how much of what it swings lands.
func _strafe() -> void:
	for sprinting: bool in [false, true]:
		var hurt := 0
		var swings := 0
		for round_nr in 3:
			await fresh()
			seed(50 + round_nr)
			level.get_node("Dummy").queue_free()
			brute.aggro_range = 100.0
			place(hero, Vector3(0, 0, 2))
			place(brute, Vector3.ZERO)
			await phys(5)
			act("lock_on")
			Input.action_press("move_right")
			var last := hero.health
			var was := brute.state
			for f in 60 * 20:
				if hero.global_position.distance_to(brute.global_position) > 2.0:
					Input.action_press("move_forward")
				else:
					Input.action_release("move_forward")
				if sprinting and not hero._sprint_winded:
					Input.action_press("sprint")
				else:  # out of breath: let go, then press again, like a player would
					Input.action_release("sprint")
				await phys(1)
				swings += int(brute.state == Brute.State.ATTACK and was != Brute.State.ATTACK)
				was = brute.state
				hurt += int(hero.health < last)
				hero.health = hero.max_health
				last = hero.health
		check("circling at a %s is not safe" % ("sprint" if sprinting else "run"), hurt >= swings * 0.3 and swings > 10, "%d of %d swings hit" % [hurt, swings])


## The valley: sprint every way through, then sprint and jump at the whole edge of the land.
func _valley() -> void:
	await fresh("res://scenes/levels/first_valley.tscn")
	var world: ValleyWorld = level.get_node("World")
	var to_ground := func(p: Vector2) -> Vector3: return Vector3(p.x, world.height(p.x, p.y) + 0.1, p.y)
	Input.action_press("sprint")
	var routes := {
		"east path": [[1, 85], [1, 74], [5, 61], [18, 46], [33, 32], [40, 15], [41, -2], [43, -17], [34, -30], [19, -34], [6, -29.5], [-3, -28], [-6, -30.5], [-5, -42], [-5, -50]],
		"west path": [[1, 85], [1, 74], [-8, 60], [-22, 48], [-38, 36], [-51, 18], [-57, -2], [-50, -22], [-37, -34], [-24, -28.5], [-13, -26.5], [-6, -29.5], [-5, -42], [-5, -50]],
		"over the mound": [[-6, -57], [-6, -76], [-6, -57]],
	}
	for title: String in routes:
		var way: Array = routes[title]
		place(hero, to_ground.call(Vector2(way[0][0], way[0][1])))
		await phys(10)
		Input.action_press("move_forward")
		var ticks := 0
		var air := 0
		var stuck := ""
		for p: Array in way:
			var idle := 0
			while stuck == "" and Vector2(p[0] - hero.global_position.x, p[1] - hero.global_position.z).length() > 1.5:
				face(atan2(hero.global_position.x - p[0], hero.global_position.z - p[1]))
				await phys(1)
				ticks += 1
				air += int(not hero.is_on_floor())
				idle = idle + 1 if speed() < 1.0 else 0
				if idle > 60:
					stuck = "stuck at %s" % hero.global_position
		Input.action_release("move_forward")
		check(title + ": sprints through, feet on the ground", stuck == "" and air < ticks * 0.03, "%.1f s, %d of %d ticks in the air %s" % [ticks / 60.0, air, ticks, stuck])
	var fence := PackedVector2Array()
	for p: Array in (load("res://assets/models/valley/land/layout.json") as JSON).data.boundary:
		fence.append(Vector2(p[0], p[1]))
	var out := []
	for i in fence.size():
		var a := fence[i]
		var b := fence[(i + 1) % fence.size()]
		var at := a.lerp(b, 0.5)
		var outward := (b - a).orthogonal().normalized()
		if Geometry2D.is_point_in_polygon(at + outward, fence):
			outward = -outward
		place(hero, to_ground.call(at - outward * 6.0))
		hero.stamina = hero.max_stamina
		face(atan2(-outward.x, -outward.y))
		Input.action_press("move_forward")
		for f in 90:
			if f % 40 == 20:
				Input.action_press("jump")
			elif f % 40 == 35:
				Input.action_release("jump")
			await phys(1)
		Input.action_release("jump")
		Input.action_release("move_forward")
		var p := Vector2(hero.global_position.x, hero.global_position.z)
		if hero.global_position.y < world.height(p.x, p.y) - 0.6 or (not Geometry2D.is_point_in_polygon(p, fence)
				and p.distance_to(Geometry2D.get_closest_point_to_segment(p, a, b)) > 1.0):
			out.append(p.snappedf(0.1))
	check("nobody sprints off the land", out.is_empty(), str(out))


## Tamza's threshing floor: sprint and jump at the ring wall all around.
func _floor() -> void:
	await fresh("res://scenes/levels/tamza_floor.tscn")
	place(brute, Vector3(0, 0, 4))
	Input.action_press("sprint")
	Input.action_press("move_forward")
	var worst := 0.0
	var lowest := 0.0
	for i in 24:
		var yaw := TAU * i / 24
		place(hero, Vector3(-sin(yaw), 0, -cos(yaw)) * 6.0)
		hero.stamina = hero.max_stamina
		face(yaw)
		for f in 70:
			if f == 24:
				Input.action_press("jump")
			elif f == 40:
				Input.action_release("jump")
			await phys(1)
			worst = maxf(worst, Vector2(hero.global_position.x, hero.global_position.z).length())
			lowest = minf(lowest, hero.global_position.y)
	check("nobody sprints off the threshing floor", worst < 11.6 and lowest > -0.05, "radius %.2f m" % worst)
