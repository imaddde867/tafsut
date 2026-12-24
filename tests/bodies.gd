extends SceneTree
## The visible bodies and sounds must tell the truth about the fight and never change it.
## Run:  godot --headless --fixed-fps 60 --path . --script res://tests/bodies.gd

var hero: Hero
var brute: Brute
var fails := 0


func _initialize() -> void:
	_run()


func check(what: String, ok: bool, detail := "") -> void:
	print(("PASS " if ok else "FAIL ") + what + "  " + detail)
	fails += int(not ok)


func phys(n: int) -> void:
	for i in n:
		await physics_frame


## How far forward of the fighter the visible weapon ends.
func reach(body: BodyRig, length: float) -> float:
	var w := body._parts["Weapon"] as Node3D
	var tip := w.global_transform * Vector3(0, 0, -length)
	var from := body.fighter.global_position
	return Vector2(tip.x - from.x, tip.z - from.z).length()


func played(who: Node, sound: String) -> bool:
	return (who.get_node("Sounds")._voices[sound] as AudioStreamPlayer3D).playing


func _run() -> void:
	var arena := (load("res://scenes/levels/arena.tscn") as PackedScene).instantiate()
	root.add_child(arena)
	await phys(5)
	hero = arena.get_node("Hero")
	brute = arena.get_node("Brute")
	var hero_body := hero.get_node("Pivot/Body") as BodyRig
	var brute_body := brute.get_node("Pivot/Body") as BodyRig
	check("bodies shown, capsules hidden", hero_body.visible and brute_body.visible and not (hero.get_node("Pivot/Visual/Mesh") as Node3D).visible)

	# Hero: the blade must visibly reach about as far as the old one did in each swing.
	brute.aggro_range = 0.0
	brute.global_position += Vector3(0, 0, -30)
	await phys(10)
	for i in 3:
		hero._set_state(Hero.State.ATTACK)
		hero._combo_index = i
		hero._start_swing(false)
		var best := 0.0
		var old := 0.0
		var heard := false
		while hero.state == Hero.State.ATTACK and hero._phase != Hero.Phase.RECOVERY:
			await process_frame
			if hero._in_hit_window():
				best = maxf(best, reach(hero_body, 0.82))
				var tip := hero.weapon_pivot.global_transform * Vector3(0, 0, -1.05)
				old = maxf(old, Vector2(tip.x - hero.global_position.x, tip.z - hero.global_position.z).length())
				heard = heard or played(hero, "swing")
		check("swing %d: visible reach is honest" % (i + 1), absf(best - old) < 0.45, "body %.2f m, capsule %.2f m" % [best, old])
		check("swing %d: heard" % (i + 1), heard)
		await phys(50)

	# Brute: every warning glows on the body in the right colour, with the right voice, and the club gets there.
	hero._invuln = 999.0
	for attack in brute.moveset:
		brute._respawn()
		hero.global_position = brute.global_position + Vector3(0, 0, 2.4)
		hero.reset_physics_interpolation()
		await phys(10)
		brute._start_attack(attack)
		await phys(3)
		var voice := "roar" if attack.unblockable else "grunt"
		var voiced := played(brute, voice)
		while brute.state == Brute.State.WINDUP and brute.time_to_strike() > 0.05:
			await physics_frame
		await process_frame
		var glow: float = brute_body._material.get_shader_parameter("warn")
		var tint: Color = brute_body._material.get_shader_parameter("warn_color")
		check("%s: warning glows" % attack.resource_path.get_file(), glow > 3.0 and tint == (Brute.RED if attack.unblockable else Brute.ORANGE), "strength %.1f" % glow)
		check("%s: %s heard" % [attack.resource_path.get_file(), voice], voiced)
		var best := 0.0
		var shape := brute.attack_box.get_node("Shape") as CollisionShape3D
		var hits_to := -shape.position.z + (shape.shape as BoxShape3D).size.z * 0.5
		while brute.state in [Brute.State.WINDUP, Brute.State.ATTACK]:
			await process_frame
			if brute.state == Brute.State.ATTACK:
				best = maxf(best, reach(brute_body, 0.9))
		# In a charge he covers 0.2 m per tick, so the hit comes at most three ticks before the body is seen to touch.
		check("%s: visible reach is honest" % attack.resource_path.get_file(), best > hits_to - (0.7 if attack.hits[0].lunge > 8.0 else 0.35) and best < hits_to + 0.7, "body %.2f m, hits up to %.2f m" % [best, hits_to])

	# F2 swaps to capsules and back.
	var key := InputEventKey.new()
	key.physical_keycode = KEY_F2
	key.pressed = true
	Input.parse_input_event(key)
	await phys(3)
	check("F2 shows the capsules", not hero_body.visible and not brute_body.visible and (brute.get_node("Pivot/Visual/Mesh") as Node3D).visible)
	Input.parse_input_event(key)
	await phys(3)
	check("F2 brings the bodies back", hero_body.visible and brute_body.visible)
	print("BODIES OK" if fails == 0 else "BODIES FAILED %d" % fails)
	quit(fails)
