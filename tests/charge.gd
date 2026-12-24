extends SceneTree
## The red charge: running or circling to the side gets hit, a roll at the right moment does not.
## Run:  godot --headless --fixed-fps 60 --path . --script res://tests/charge.gd

const CHARGE := preload("res://resources/attacks/brute/charge.tres")

var fails := 0


func _initialize() -> void:
	_run()


func phys(n: int) -> void:
	for i in n:
		await physics_frame


func check(title: String, ok: bool, detail := "") -> void:
	print(("PASS " if ok else "FAIL ") + title + "  " + detail)
	fails += int(not ok)


## One charge from `distance` meters. roll_at: seconds after the strike starts (negative = before), INF = no roll.
func hit_by_charge(distance: float, locked: bool, moving: bool, roll_at := INF) -> bool:
	var arena := (load("res://scenes/levels/arena.tscn") as PackedScene).instantiate()
	root.add_child(arena)
	await phys(2)
	var hero: Hero = arena.get_node("Hero")
	var brute: Brute = arena.get_node("Brute")
	arena.get_node("Dummy").queue_free()
	brute.moveset = [] as Array[AttackData]
	brute.move_speed = 0.0
	brute.global_position = Vector3.ZERO
	brute.pivot.rotation.y = PI
	hero.global_position = Vector3(0, 0, distance)
	hero.camera_rig._target_yaw = 0.0
	hero.camera_rig.rotation.y = 0.0
	await phys(2)
	if locked:
		hero._set_lock(brute)
	brute._start_attack(CHARGE)
	if moving:
		Input.action_press("move_right")
	var rolled := false
	for f in 90:
		var since := INF
		if brute.state == Brute.State.WINDUP:
			since = -brute._timer
		elif brute.state == Brute.State.ATTACK:
			since = CHARGE.hits[0].active - brute._timer
		if not rolled and since < INF and since >= roll_at:
			rolled = true
			hero._last_input_dir = Vector3.RIGHT
			hero._try_dodge()
		await phys(1)
	Input.action_release("move_right")
	var hurt := hero.health < hero.max_health
	arena.queue_free()
	await phys(1)
	Engine.time_scale = 1.0
	return hurt


func _run() -> void:
	seed(3)
	for distance: float in [5.2, 6.5]:
		var standing := 0
		var running := 0
		var circling := 0
		var rolls := 0
		for i in 6:
			standing += int(await hit_by_charge(distance, true, false))
			running += int(await hit_by_charge(distance, false, true))
			circling += int(await hit_by_charge(distance, true, true))
			rolls += int(await hit_by_charge(distance, true, false, -0.2 + 0.05 * i))
		check("from %.1f m: standing still is hit" % distance, standing == 6, "%d/6" % standing)
		check("from %.1f m: running aside is hit" % distance, running >= 5, "%d/6" % running)
		check("from %.1f m: circling is hit" % distance, circling >= 5, "%d/6" % circling)
		check("from %.1f m: a roll from 0.2 s before to 0.05 s after the start escapes" % distance, rolls == 0, "%d/6" % rolls)
	print("CHARGE ", "OK" if fails == 0 else "%d FAILED" % fails)
	quit(fails)
