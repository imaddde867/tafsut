extends CharacterBody3D
## The Brute: melee enemy with a small moveset, Lies of P style.
##
## Reading rules for the player:
##   ORANGE glow = blockable. Guard it, perfect-guard it, or dodge it.
##   RED glow    = unblockable. Guarding does nothing: dodge or get out of the way.
##   The glow is brightest right before the hit lands, so watch the glow, not the club.
##
## Poise: hits and perfect guards fill a poise meter (yellow bar). When it fills, the brute
## goes GROGGY and can take a Fatal Attack. Normal hits never interrupt its attacks.

enum State { IDLE, CHASE, WINDUP, ATTACK, RECOVER, STAGGER, GROGGY, DOWN, DEAD }

@export var max_health := 200
@export var move_speed := 4.2       ## Still a bit slower than the hero's 5 m/s run.
@export var turn_speed := 6.0
@export var aggro_range := 14.0
@export var windup_tracking := 1.6  ## Turn strength while winding up: it follows you, a step aside is not enough.
@export var commit_time := 0.15     ## Last seconds of a windup where it stops turning (your dodge/guard window).
@export var strike_tracking := 0.35 ## Slight turning during the swing itself.
@export var stagger_time := 0.45
@export var knockback_friction := 14.0
@export var respawn_time := 3.0
@export var gravity := 25.0
@export var charge_cooldown := 5.0  ## Seconds between unblockable charges.
@export var timing_jitter := 0.15   ## Windups vary +/- this fraction, so you can't count a rhythm.
@export var follow_up_chance := 0.35 ## Chance to chain straight into another attack instead of recovering.
@export var stalk_chance := 0.4     ## Chance to circle you for a moment after recovering.
@export var retaliate_hits := 3     ## Take this many hits in quick succession while not attacking...
@export var retaliate_window := 1.3 ## ...within this many seconds, and it snaps back with a fast jab.

@export_group("Poise")
@export var max_poise := 100.0
@export var poise_decay := 12.0        ## Per second, after the delay.
@export var poise_decay_delay := 2.5   ## Keep up the pressure or it drains.
@export var groggy_time := 3.0         ## Window to land the Fatal Attack.
@export var down_time := 1.6           ## Time on the ground after a Fatal Attack.

const CLUB_REST := Vector3(-30, 0, 0)
const ORANGE := Color(1.0, 0.45, 0.05)
const RED := Color(1.0, 0.05, 0.02)

## The moveset. Each attack is a list of hits; each hit has its own windup (telegraph),
## active window, club poses, damage and forward lunge. "recover" is the punish window
## after the last hit. min/max range decide when the brute may choose it.
const ATTACKS := {
	"slam": {
		"weight": 35, "min_range": 0.0, "max_range": 2.0, "recover": 0.65, "unblockable": false,
		"hits": [
			{"windup": 0.5, "raise": Vector3(115, 0, 0), "strike": Vector3(-75, 0, 0),
			 "active": 0.15, "damage": 22, "knockback": 6.0, "lunge": 0.0},
		],
	},
	# Same look as the slam, but it HOLDS the club up. Punishes panic-dodging and early guards.
	"delayed_slam": {
		"weight": 20, "min_range": 0.0, "max_range": 2.0, "recover": 0.8, "unblockable": false,
		"hits": [
			{"windup": 1.15, "windup_range": [0.85, 1.45], "raise": Vector3(125, 0, 0), "strike": Vector3(-75, 0, 0),
			 "active": 0.15, "damage": 26, "knockback": 6.5, "lunge": 0.0, "raise_time": 0.35},
		],
	},
	# Two horizontal swings that step forward: right-to-left, then back left-to-right.
	"sweep_combo": {
		"weight": 30, "min_range": 0.0, "max_range": 2.4, "recover": 0.6, "unblockable": false,
		"hits": [
			{"windup": 0.38, "raise": Vector3(0, -95, 0), "strike": Vector3(0, 85, 0),
			 "active": 0.16, "damage": 14, "knockback": 3.5, "lunge": 3.0},
			{"windup": 0.25, "raise": Vector3(0, 95, 0), "strike": Vector3(0, -85, 0),
			 "active": 0.16, "damage": 16, "knockback": 5.0, "lunge": 3.0},
		],
	},
	# Quick, short poke with a small step. Punishes greed after you finish a combo.
	"jab": {
		"weight": 25, "min_range": 0.0, "max_range": 2.3, "recover": 0.45, "unblockable": false,
		"hits": [
			{"windup": 0.28, "raise": Vector3(35, -20, 0), "strike": Vector3(-15, 5, 0),
			 "active": 0.12, "damage": 12, "knockback": 4.0, "lunge": 4.0},
		],
	},
	# Red. Rushes forward with the club out. Guarding is useless: dodge sideways.
	"charge": {
		"weight": 0, "min_range": 3.5, "max_range": 6.0, "recover": 0.9, "unblockable": true,
		"hits": [
			{"windup": 0.6, "raise": Vector3(25, 0, 0), "strike": Vector3(0, 0, 0),
			 "active": 0.45, "damage": 35, "knockback": 9.0, "lunge": 10.0},
		],
	},
}

var state := State.IDLE
var health := 0
var poise := 0.0
var _poise_timer := 0.0
var _timer := 0.0
var _knockback := Vector3.ZERO
var _home := Vector3.ZERO
var _hit_hero := false
var _hero: Node3D
var _club_tween: Tween
var _skin: StandardMaterial3D
var _flash_material := StandardMaterial3D.new()
var _poise_fill: MeshInstance3D
var _poise_bg: MeshInstance3D
var _fatal_label: Label3D

var _attack_name := ""
var _hit_index := 0
var _last_attack := ""
var _charge_ready_at := 3.0   ## Seconds (game clock) when the charge is next allowed.
var _clock := 0.0
var _decide_timer := 0.0
var _windup_total := 1.0   ## This windup's actual length (after random jitter).
var _stalk_timer := 0.0
var _stalk_dir := 1.0
var _recent_hits: Array[float] = []
var _layer := 0  ## Collision layer from the scene, restored on respawn.

@onready var body: MeshInstance3D = $Body
@onready var club_pivot: Node3D = $Body/ClubPivot
@onready var attack_box: Area3D = $Body/AttackBox
@onready var label: Label3D = $HealthLabel


func _ready() -> void:
	_layer = collision_layer
	health = max_health
	_home = global_position
	# Own copy of the material, so the telegraph glow doesn't light up every enemy at once.
	_skin = (body.mesh.material as StandardMaterial3D).duplicate()
	body.material_override = _skin
	_flash_material.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_flash_material.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_flash_material.albedo_color = Color(1, 1, 1, 0.85)
	club_pivot.rotation_degrees = CLUB_REST
	_build_poise_ui()
	_update_label()


func _physics_process(delta: float) -> void:
	_clock += delta
	if global_position.y < -20.0:  # safety net: fell out of the world
		global_position = _home
		reset_physics_interpolation()
		velocity = Vector3.ZERO
	if not is_on_floor():
		velocity.y -= gravity * delta
	if _hero == null:
		_hero = get_tree().get_first_node_in_group("player") as Node3D

	var hero_ok: bool = _hero != null and not _hero.is_dead()
	var to_hero := Vector3.ZERO
	var dist := INF
	if hero_ok:
		to_hero = _hero.global_position - global_position
		to_hero.y = 0.0
		dist = to_hero.length()

	_timer -= delta
	_update_poise(delta)
	var move := Vector3.ZERO
	match state:
		State.IDLE:
			if hero_ok and dist < aggro_range:
				_enter(State.CHASE)
		State.CHASE:
			if not hero_ok or dist > aggro_range * 1.5:
				_enter(State.IDLE)
			else:
				_face(to_hero, delta, 1.0)
				_stalk_timer -= delta
				var choice := "" if (_stalk_timer > 0.0 and dist > 1.6) else _choose_attack(dist, delta)
				if choice != "":
					_stalk_timer = 0.0
					_start_attack(choice)
				elif _stalk_timer > 0.0:
					# Circle the hero at a menacing distance, then come in when you least expect it.
					var side := to_hero.normalized().cross(Vector3.UP) * _stalk_dir
					var keep := 0.0 if dist > 3.0 else -0.5
					move = (side + to_hero.normalized() * keep).normalized() * move_speed * 0.6
				else:
					move = to_hero.normalized() * move_speed
		State.WINDUP:
			# Follows you through the windup, commits only at the very end: reading the glow and
			# reacting at the right moment is what beats it, not drifting a step to the side.
			var lock_at := 0.2 if _attack_name == "charge" else commit_time
			var tracking := 0.0 if _timer < lock_at else windup_tracking
			_face(to_hero, delta, tracking)
			_skin.emission_energy_multiplier = 4.0 * clampf(1.0 - _timer / _windup_total, 0.0, 1.0)
			if _timer <= 0.0:
				_enter(State.ATTACK)
		State.ATTACK:
			if _attack_name != "charge":
				_face(to_hero, delta, strike_tracking)
			move = _facing() * float(_current_hit()["lunge"])
			_check_attack_hit()
			if _timer <= 0.0:
				_hit_index += 1
				if _hit_index < ATTACKS[_attack_name]["hits"].size():
					_enter(State.WINDUP)  # next hit of the combo
				elif dist <= 2.3 and randf() < follow_up_chance and _attack_name != "charge":
					_follow_up()  # no breather: straight into another attack
				else:
					_enter(State.RECOVER)
		State.RECOVER, State.STAGGER:
			if _timer <= 0.0:
				_enter(State.CHASE)
				if randf() < stalk_chance:
					_stalk_timer = randf_range(0.5, 1.2)
					_stalk_dir = 1.0 if randf() < 0.5 else -1.0
		State.GROGGY:
			if _timer <= 0.0:
				_recover_from_groggy()
		State.DOWN:
			if _timer <= 0.0:
				create_tween().set_process_mode(Tween.TWEEN_PROCESS_PHYSICS).tween_property(body, "rotation:x", 0.0, 0.35).set_trans(Tween.TRANS_BACK)
				_enter(State.CHASE)
		State.DEAD:
			pass

	velocity.x = move.x + _knockback.x
	velocity.z = move.z + _knockback.z
	_knockback = _knockback.move_toward(Vector3.ZERO, knockback_friction * delta)
	move_and_slide()


## Picks an attack that fits the distance. Close: weighted random among melee moves, never
## the same one twice in a row. Mid range: sometimes the charge (on a cooldown).
func _choose_attack(dist: float, delta: float) -> String:
	_decide_timer -= delta
	if dist > 2.0 and _decide_timer > 0.0:
		return ""
	if dist > 2.0:
		_decide_timer = 0.5  # don't re-roll the charge every frame
	var options: Array[String] = []
	var weights: Array[float] = []
	for key in ATTACKS:
		var a: Dictionary = ATTACKS[key]
		if dist < a["min_range"] or dist > a["max_range"]:
			continue
		if key == "charge":
			if _clock < _charge_ready_at or randf() > 0.35:
				continue
			return "charge"
		if dist > 2.0:
			continue  # melee moves only once actually in reach
		var w := float(a["weight"]) * (0.25 if key == _last_attack else 1.0)
		options.append(key)
		weights.append(w)
	if options.is_empty():
		return ""
	var total := 0.0
	for w in weights:
		total += w
	var roll := randf() * total
	for i in options.size():
		roll -= weights[i]
		if roll <= 0.0:
			return options[i]
	return options[-1]


func _start_attack(attack: String) -> void:
	_attack_name = attack
	_last_attack = attack
	_hit_index = 0
	if attack == "charge":
		_charge_ready_at = _clock + charge_cooldown
	_skin.emission = RED if ATTACKS[attack]["unblockable"] else ORANGE
	_enter(State.WINDUP)


## Chains a new attack right after the last one, with a short pause so it stays readable.
func _follow_up() -> void:
	var options: Array[String] = ["slam", "sweep_combo", "jab", "delayed_slam"]
	options.erase(_attack_name)
	_start_attack(options[randi() % options.size()])
	_timer += 0.12  # tiny breather on the new windup
	_windup_total = _timer  # keep the glow ramp in sync with the longer windup


func _current_hit() -> Dictionary:
	return ATTACKS[_attack_name]["hits"][_hit_index]


func _enter(new_state: State) -> void:
	state = new_state
	if new_state != State.GROGGY:
		_fatal_label.visible = false  # the FATAL prompt only exists while groggy
	match new_state:
		State.CHASE, State.IDLE:
			_attack_name = ""
		State.WINDUP:
			var hit := _current_hit()
			if hit.has("windup_range"):
				_timer = randf_range(hit["windup_range"][0], hit["windup_range"][1])
			else:
				_timer = hit["windup"] * randf_range(1.0 - timing_jitter, 1.0 + timing_jitter)
			_windup_total = _timer
			_skin.emission_enabled = true
			_skin.emission_energy_multiplier = 0.0
			_move_club(hit["raise"], hit.get("raise_time", hit["windup"] * 0.8), Tween.TRANS_SINE)
		State.ATTACK:
			var hit := _current_hit()
			_timer = hit["active"]
			_hit_hero = false
			_skin.emission_energy_multiplier = 6.0
			_move_club(hit["strike"], minf(0.08, hit["active"]), Tween.TRANS_QUAD)
		State.RECOVER:
			_timer = ATTACKS[_attack_name]["recover"]
			_skin.emission_enabled = false
			_move_club(CLUB_REST, _timer * 0.8, Tween.TRANS_SINE)
		State.STAGGER:
			_timer = stagger_time
			_skin.emission_enabled = false
			_move_club(CLUB_REST, 0.15, Tween.TRANS_SINE)
		State.GROGGY:
			_timer = groggy_time
			_skin.emission_enabled = false
			_recent_hits.clear()  # hits on a helpless enemy must not trigger a retaliation later
			_move_club(Vector3(-85, 0, 0), 0.2, Tween.TRANS_SINE)  # club hangs limp
			create_tween().set_process_mode(Tween.TWEEN_PROCESS_PHYSICS).tween_property(body, "rotation:x", -0.45, 0.25)  # slumps forward
			_fatal_label.visible = true
		State.DOWN:
			_timer = down_time
			_recent_hits.clear()
			_skin.emission_enabled = false
			create_tween().set_process_mode(Tween.TWEEN_PROCESS_PHYSICS).tween_property(body, "rotation:x", 1.35, 0.2)  # knocked onto its back


func _move_club(pose: Vector3, time: float, trans: Tween.TransitionType) -> void:
	if _club_tween:
		_club_tween.kill()
	_club_tween = create_tween().set_process_mode(Tween.TWEEN_PROCESS_PHYSICS)
	_club_tween.tween_property(club_pivot, "rotation_degrees", pose, time).set_trans(trans)


func _face(dir: Vector3, delta: float, strength: float) -> void:
	if dir.length() < 0.01 or strength <= 0.0:
		return
	var yaw := atan2(-dir.x, -dir.z)
	body.rotation.y = lerp_angle(body.rotation.y, yaw, 1.0 - exp(-turn_speed * strength * delta))


func _facing() -> Vector3:
	return -body.global_transform.basis.z


func _check_attack_hit() -> void:
	if _hit_hero:
		return
	var hit := _current_hit()
	for target in attack_box.get_overlapping_bodies():
		if target.is_in_group("player"):
			_hit_hero = true
			var push := target.global_position - global_position
			push.y = 0.0
			target.take_hit(hit["damage"], push.normalized() * float(hit["knockback"]), self,
				ATTACKS[_attack_name]["unblockable"])
			if _attack_name == "charge":
				_timer = minf(_timer, 0.05)  # stop rushing once it connects


func is_alive() -> bool:
	return state != State.DEAD


func is_groggy() -> bool:
	return state == State.GROGGY


# --- Taking damage ------------------------------------------------------------------------

## Called by the hero's sword. Normal hits never interrupt; they build poise instead.
func take_hit(damage: int, knockback: Vector3, poise_damage := 10.0) -> void:
	if state == State.DEAD:
		return
	health = maxi(health - damage, 0)
	_knockback = knockback if state != State.GROGGY else knockback * 0.3
	_update_label()
	_flash()
	_squash()
	if health == 0:
		_die()
		return
	apply_poise(poise_damage)
	if state == State.IDLE:
		_enter(State.CHASE)
	_maybe_retaliate()


## Anti-mash: being chipped repeatedly while it isn't attacking triggers a fast jab that
## cuts through its own recovery. Two or three clean hits are safe; greed is not.
func _maybe_retaliate() -> void:
	_recent_hits.append(_clock)
	while not _recent_hits.is_empty() and _clock - _recent_hits[0] > retaliate_window:
		_recent_hits.pop_front()
	if _recent_hits.size() >= retaliate_hits and state in [State.CHASE, State.RECOVER, State.STAGGER]:
		_recent_hits.clear()
		_start_attack("jab")
		_timer = 0.22  # faster than a normal jab windup
		_windup_total = _timer


## Also called by the hero's perfect guard.
func apply_poise(amount: float) -> void:
	if state in [State.DEAD, State.GROGGY, State.DOWN]:
		return
	poise = minf(poise + amount, max_poise)
	_poise_timer = poise_decay_delay
	if poise >= max_poise:
		_enter(State.GROGGY)


## The Fatal Attack: big damage, knocks it down, resets poise.
func take_fatal(damage: int, knockback: Vector3) -> void:
	if state == State.DEAD:
		return
	health = maxi(health - damage, 0)
	poise = 0.0
	_knockback = knockback
	_update_label()
	_flash()
	if health == 0:
		_fatal_label.visible = false
		_die()
		return
	_enter(State.DOWN)


func _recover_from_groggy() -> void:
	poise = 0.0
	_fatal_label.visible = false
	create_tween().set_process_mode(Tween.TWEEN_PROCESS_PHYSICS).tween_property(body, "rotation:x", 0.0, 0.25)
	_enter(State.CHASE)


func _update_poise(delta: float) -> void:
	_poise_timer -= delta
	if _poise_timer <= 0.0 and state != State.GROGGY:
		poise = maxf(poise - poise_decay * delta, 0.0)
	var ratio := poise / max_poise if state != State.GROGGY else 1.0
	_poise_fill.scale.x = maxf(ratio, 0.001)
	_poise_bg.visible = state != State.DEAD and (poise > 0.0 or state == State.GROGGY)
	_poise_fill.visible = _poise_bg.visible


func _flash() -> void:
	body.material_overlay = _flash_material
	await get_tree().create_timer(0.08).timeout
	body.material_overlay = null


func _squash() -> void:
	body.scale = Vector3(1.12, 0.88, 1.12)
	create_tween().set_process_mode(Tween.TWEEN_PROCESS_PHYSICS).tween_property(body, "scale", Vector3.ONE, 0.18) \
		.set_trans(Tween.TRANS_ELASTIC).set_ease(Tween.EASE_OUT)


func _die() -> void:
	state = State.DEAD
	_fatal_label.visible = false
	label.text = "KO"
	collision_layer = 0
	poise = 0.0
	_skin.emission_enabled = false
	_move_club(CLUB_REST, 0.2, Tween.TRANS_SINE)
	await get_tree().create_timer(0.25).timeout
	create_tween().set_process_mode(Tween.TWEEN_PROCESS_PHYSICS).tween_property(body, "scale", Vector3(1.0, 0.05, 1.0), 0.3)
	await get_tree().create_timer(respawn_time).timeout
	global_position = _home
	reset_physics_interpolation()
	_knockback = Vector3.ZERO
	health = max_health
	collision_layer = _layer
	_recent_hits.clear()
	_poise_timer = 0.0
	_stalk_timer = 0.0
	body.rotation.x = 0.0
	create_tween().set_process_mode(Tween.TWEEN_PROCESS_PHYSICS).tween_property(body, "scale", Vector3.ONE, 0.25).set_trans(Tween.TRANS_BACK)
	_update_label()
	_enter(State.IDLE)


func _update_label() -> void:
	label.text = "%d / %d" % [health, max_health]


## Poise bar (yellow, under the HP numbers) and the FATAL prompt, built in code.
func _build_poise_ui() -> void:
	_poise_bg = _make_bar(Color(0, 0, 0, 0.6), 0)
	_poise_fill = _make_bar(Color(1.0, 0.8, 0.15), 1)
	_fatal_label = Label3D.new()
	_fatal_label.text = "FATAL"
	_fatal_label.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	_fatal_label.no_depth_test = true
	_fatal_label.font_size = 64
	_fatal_label.outline_size = 14
	_fatal_label.modulate = Color(1.0, 0.25, 0.15)
	_fatal_label.position = Vector3(0, 2.95, 0)
	_fatal_label.visible = false
	add_child(_fatal_label)


func _make_bar(color: Color, priority: int) -> MeshInstance3D:
	var q := QuadMesh.new()
	q.size = Vector2(1.0, 0.07)
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.billboard_mode = BaseMaterial3D.BILLBOARD_ENABLED
	m.billboard_keep_scale = true
	m.no_depth_test = true
	m.render_priority = priority
	m.albedo_color = color
	q.material = m
	var mi := MeshInstance3D.new()
	mi.mesh = q
	mi.position = Vector3(0, 2.25, 0)
	mi.visible = false
	add_child(mi)
	return mi
