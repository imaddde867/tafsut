extends CharacterBody3D
## The eye in the late afternoon test: starts at the approved view, walks and looks around, switches
## quality, and measures how smoothly the scene runs.

const EYE_HEIGHT := 2.1            ## Same as the approved picture.
const WALK := 2.4
const RUN := 6.0
const MOUSE_SPEED := 0.0022
const STICK_SPEED := 2.2
const START := Vector2(0.0, 0.6)
const START_LOOK := Vector3(-0.2, 2.446, -14.0)
const LIMITS := Rect2(-40.0, -66.0, 80.0, 68.0)   ## Where there is something to see, x and z.
const QUALITY_NAMES: Array[String] = ["Low", "Medium", "High"]
const MEASURE_SECONDS := 10.0      ## Per quality.
const SETTLE_SECONDS := 1.5        ## Not counted, right after a quality change.

@export var world: LateAfternoonWorld

var _quality := LateAfternoonWorld.Quality.HIGH
var _frames: Array[float] = []     # seconds per frame, the last few seconds
var _frames_total := 0.0           # their sum, so it need not be added up every frame
var _text_age := 1.0               # seconds since the text was last written
var _measuring := false
var _results: Array[String] = []

@onready var _camera: Camera3D = $Camera
@onready var _info: Label = $Screen/Info


func _ready() -> void:
	_go_to_start()
	if DisplayServer.get_name() != "headless":
		Input.mouse_mode = Input.MOUSE_MODE_CAPTURED


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventMouseMotion and Input.mouse_mode == Input.MOUSE_MODE_CAPTURED and not _measuring:
		_look((event as InputEventMouseMotion).relative * MOUSE_SPEED)
	elif event is InputEventMouseButton and event.is_pressed():
		Input.mouse_mode = Input.MOUSE_MODE_CAPTURED
	var key := event as InputEventKey
	if key == null or not key.pressed or key.echo:
		return
	match key.keycode:
		KEY_ESCAPE:
			if Input.mouse_mode == Input.MOUSE_MODE_CAPTURED:
				Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
			else:
				get_tree().quit()
		KEY_H:
			_info.visible = not _info.visible
	if _measuring:
		return
	match key.keycode:
		KEY_1, KEY_2, KEY_3:
			_set_quality(key.keycode - KEY_1)
		KEY_R:
			_go_to_start()
		KEY_M:
			_measure()


func _process(delta: float) -> void:
	_frames.append(delta)
	_frames_total += delta
	if not _measuring:
		while _frames.size() > 2 and _frames_total > 3.0:
			_frames_total -= _frames.pop_front()
		_look(Input.get_vector("look_left", "look_right", "look_up", "look_down") * STICK_SPEED * delta)
	# Not every frame, and without statistics while measuring: the text must not slow what it measures.
	_text_age += delta
	if _info.visible and _text_age > 0.25:
		_text_age = 0.0
		_info.text = _text()


func _physics_process(_delta: float) -> void:
	if not _measuring:
		var input := Input.get_vector("move_left", "move_right", "move_forward", "move_back")
		var speed := RUN if Input.is_action_pressed("sprint") else WALK
		var direction := Basis(Vector3.UP, rotation.y) * Vector3(input.x, 0.0, input.y)
		velocity = direction * speed
		move_and_slide()
		_stand(Vector2(position.x, position.z))
	world.walk_through_grass(position)


func _look(turn: Vector2) -> void:
	rotation.y -= turn.x
	_camera.rotation.x = clampf(_camera.rotation.x - turn.y, -1.4, 1.4)


## Puts the feet on the ground at x, z.
func _stand(place: Vector2) -> void:
	place = place.clamp(LIMITS.position, LIMITS.end)
	position = Vector3(place.x, world.height_at(place.x, place.y), place.y)


func _go_to_start() -> void:
	_stand(START)
	var to := START_LOOK - (position + Vector3.UP * EYE_HEIGHT)
	rotation.y = atan2(-to.x, -to.z)
	_camera.position.y = EYE_HEIGHT
	_camera.rotation.x = atan2(to.y, Vector2(to.x, to.z).length())
	reset_physics_interpolation()


func _set_quality(quality: LateAfternoonWorld.Quality) -> void:
	_quality = quality
	world.set_quality(quality)
	_clear_frames()


## Walks the same path once per quality and notes the average speed and the slowest moments.
func _measure() -> void:
	_measuring = true
	_results.clear()
	var before := _quality
	var vsync := DisplayServer.window_get_vsync_mode()
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	for quality: LateAfternoonWorld.Quality in [2, 1, 0]:
		_go_to_start()
		_set_quality(quality)
		await get_tree().create_timer(SETTLE_SECONDS).timeout
		_clear_frames()
		var turned := rotation.y
		var time := 0.0
		while time < MEASURE_SECONDS:
			time += get_process_delta_time()
			var part := time / MEASURE_SECONDS
			var z := START.y - 34.0 * part
			_stand(Vector2(0.9 + 1.1 * sin(-z * 0.16) * minf(part * 4.0, 1.0), z))   # beside the traveller
			rotation.y = turned + 0.7 * sin(part * TAU)
			await get_tree().process_frame
		_results.append("%s: average %d, slowest moments %d" % [QUALITY_NAMES[quality], _average(), _slowest()])
	DisplayServer.window_set_vsync_mode(vsync)
	_set_quality(before)
	_go_to_start()
	_measuring = false
	print("Late afternoon test, %s, %s\n%s" % [RenderingServer.get_video_adapter_name(), get_window().size, "\n".join(_results)])


func _clear_frames() -> void:
	_frames.clear()
	_frames_total = 0.0


func _sum(values: Array[float]) -> float:
	var total := 0.0
	for value in values:
		total += value
	return total


func _average() -> int:
	return roundi(_frames.size() / maxf(_sum(_frames), 0.001))


## Frames per second over the slowest one in a hundred frames.
func _slowest() -> int:
	var sorted := _frames.duplicate()
	sorted.sort()
	sorted.reverse()
	var count := maxi(1, floori(sorted.size() / 100.0))
	return roundi(count / maxf(_sum(sorted.slice(0, count)), 0.001))


func _text() -> String:
	if _measuring:
		return "Measuring %s quality. About 35 seconds in all, please do not touch anything." % QUALITY_NAMES[_quality]
	var lines: Array[String] = ["%d frames per second (slowest moments %d)   |   %s quality   |   %s" % [
			_average(), _slowest(), QUALITY_NAMES[_quality], get_window().size],
			"WASD walk   Ctrl run   mouse look   1 2 3 quality   R back to the start   M measure   H hide this   Esc twice to quit"]
	if not _results.is_empty():
		lines.append("Frames per second on %s\n%s" % [RenderingServer.get_video_adapter_name(), "\n".join(_results)])
	return "\n".join(lines)
