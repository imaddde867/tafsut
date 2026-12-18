extends CharacterBody3D
## Basic melee enemy: chases the hero, telegraphs an overhead slam, then is open to punishment.
## Reading rule for the player: glowing orange + club raised = sidestep, roll, or perfect guard.
##
## Poise (Lies of P style): hits and perfect guards fill a poise meter (yellow bar). When it
## fills, the enemy goes GROGGY for a few seconds and can take a Fatal Attack. Poise drains
## back down if you stop pressuring it. Normal hits never interrupt its attacks.

enum State { IDLE, CHASE, WINDUP, ATTACK, RECOVER, STAGGER, GROGGY, DOWN, DEAD }

@export var max_health := 120
@export var move_speed := 3.0       ## Slower than the hero's 5 m/s run, so you can always reposition.
@export var turn_speed := 6.0
@export var aggro_range := 14.0
@export var attack_range := 2.0
@export var windup_time := 0.65     ## Telegraph length: the hero's window to react.
@export var windup_tracking := 0.25 ## How much it keeps turning toward you during windup (0..1).
@export var active_time := 0.15
@export var recover_time := 0.9     ## Punish window after the slam.
@export var attack_damage := 15
@export var attack_knockback := 6.0
@export var stagger_time := 0.45
@export var knockback_friction := 14.0
@export var respawn_time := 3.0
@export var gravity := 25.0

@export_group("Poise")
@export var max_poise := 100.0
@export var poise_decay := 12.0        ## Per second, after the delay.
@export var poise_decay_delay := 2.5   ## Keep up the pressure or it drains.
@export var groggy_time := 3.0         ## Window to land the Fatal Attack.
@export var down_time := 1.6           ## Time on the ground after a Fatal Attack.

const CLUB_REST := Vector3(-30, 0, 0)
const CLUB_RAISED := Vector3(115, 0, 0)
const CLUB_SLAM := Vector3(-75, 0, 0)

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

@onready var body: MeshInstance3D = $Body
@onready var club_pivot: Node3D = $Body/ClubPivot
@onready var attack_box: Area3D = $Body/AttackBox
@onready var label: Label3D = $HealthLabel


func _ready() -> void:
	add_to_group("enemy")
	health = max_health
	_home = global_position
	# Own copy of the material, so the telegraph glow doesn't light up every enemy at once.
	_skin = (body.mesh.material as StandardMaterial3D).duplicate()
	_skin.emission = Color(1.0, 0.45, 0.05)
	body.material_override = _skin
	_flash_material.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_flash_material.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_flash_material.albedo_color = Color(1, 1, 1, 0.85)
	club_pivot.rotation_degrees = CLUB_REST
	_build_poise_ui()
	_update_label()


func _physics_process(delta: float) -> void:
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
			elif dist <= attack_range:
				_enter(State.WINDUP)
			else:
				move = to_hero.normalized() * move_speed
				_face(to_hero, delta, 1.0)
		State.WINDUP:
			_face(to_hero, delta, windup_tracking)  # mostly committed: a sidestep beats it
			_skin.emission_energy_multiplier = 4.0 * (1.0 - _timer / windup_time)
			if _timer <= 0.0:
				_enter(State.ATTACK)
		State.ATTACK:
			_check_attack_hit()
			if _timer <= 0.0:
				_enter(State.RECOVER)
		State.RECOVER, State.STAGGER:
			if _timer <= 0.0:
				_enter(State.CHASE)
		State.GROGGY:
			if _timer <= 0.0:
				_recover_from_groggy()
		State.DOWN:
			if _timer <= 0.0:
				create_tween().tween_property(body, "rotation:x", 0.0, 0.35).set_trans(Tween.TRANS_BACK)
				_enter(State.CHASE)
		State.DEAD:
			pass

	velocity.x = move.x + _knockback.x
	velocity.z = move.z + _knockback.z
	_knockback = _knockback.move_toward(Vector3.ZERO, knockback_friction * delta)
	move_and_slide()


func _enter(new_state: State) -> void:
	state = new_state
	match new_state:
		State.WINDUP:
			_timer = windup_time
			_skin.emission_enabled = true
			_skin.emission_energy_multiplier = 0.0
			_move_club(CLUB_RAISED, windup_time * 0.8, Tween.TRANS_SINE)
		State.ATTACK:
			_timer = active_time
			_hit_hero = false
			_skin.emission_energy_multiplier = 6.0
			_move_club(CLUB_SLAM, 0.07, Tween.TRANS_QUAD)
		State.RECOVER:
			_timer = recover_time
			_skin.emission_enabled = false
			_move_club(CLUB_REST, recover_time * 0.8, Tween.TRANS_SINE)
		State.STAGGER:
			_timer = stagger_time
			_skin.emission_enabled = false
			_move_club(CLUB_REST, 0.15, Tween.TRANS_SINE)
		State.GROGGY:
			_timer = groggy_time
			_skin.emission_enabled = false
			_move_club(Vector3(-85, 0, 0), 0.2, Tween.TRANS_SINE)  # club hangs limp
			create_tween().tween_property(body, "rotation:x", -0.45, 0.25)  # slumps forward
			_fatal_label.visible = true
		State.DOWN:
			_timer = down_time
			_fatal_label.visible = false
			create_tween().tween_property(body, "rotation:x", 1.35, 0.2)  # knocked onto its back


func _move_club(pose: Vector3, time: float, trans: Tween.TransitionType) -> void:
	if _club_tween:
		_club_tween.kill()
	_club_tween = create_tween()
	_club_tween.tween_property(club_pivot, "rotation_degrees", pose, time).set_trans(trans)


func _face(dir: Vector3, delta: float, strength: float) -> void:
	if dir.length() < 0.01:
		return
	var yaw := atan2(-dir.x, -dir.z)
	body.rotation.y = lerp_angle(body.rotation.y, yaw, 1.0 - exp(-turn_speed * strength * delta))


func _check_attack_hit() -> void:
	if _hit_hero:
		return
	for target in attack_box.get_overlapping_bodies():
		if target.is_in_group("player"):
			_hit_hero = true
			var push := target.global_position - global_position
			push.y = 0.0
			target.take_hit(attack_damage, push.normalized() * attack_knockback, self)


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
	create_tween().tween_property(body, "rotation:x", 0.0, 0.25)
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
	create_tween().tween_property(body, "scale", Vector3.ONE, 0.18) \
		.set_trans(Tween.TRANS_ELASTIC).set_ease(Tween.EASE_OUT)


func _die() -> void:
	state = State.DEAD
	label.text = "KO"
	collision_layer = 0
	poise = 0.0
	_skin.emission_enabled = false
	_move_club(CLUB_REST, 0.2, Tween.TRANS_SINE)
	await get_tree().create_timer(0.25).timeout
	create_tween().tween_property(body, "scale", Vector3(1.0, 0.05, 1.0), 0.3)
	await get_tree().create_timer(respawn_time).timeout
	global_position = _home
	_knockback = Vector3.ZERO
	health = max_health
	collision_layer = 4
	body.rotation.x = 0.0
	create_tween().tween_property(body, "scale", Vector3.ONE, 0.25).set_trans(Tween.TRANS_BACK)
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
