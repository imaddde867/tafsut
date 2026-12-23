extends Node
## The sound of the valley: wind (stronger on high ground), birds, the stream from wherever it is
## closest, and the hero's footsteps on earth or in water. All sounds are generated, see
## tools/audio/build_valley_sounds.py.

const DIR := "res://assets/audio/first_valley/"

var _hero: Hero
var _wind := AudioStreamPlayer.new()
var _birds := AudioStreamPlayer.new()
var _stream := AudioStreamPlayer3D.new()
var _fall := AudioStreamPlayer3D.new()
var _steps := AudioStreamPlayer.new()
var _splash := AudioStreamPlayer.new()
var _line := PackedVector2Array()
var _walked := 0.0
var _last := Vector3.ZERO


static func looped(file: String) -> AudioStreamWAV:
	var s := load(DIR + file) as AudioStreamWAV
	s.loop_mode = AudioStreamWAV.LOOP_FORWARD
	s.loop_begin = 0
	s.loop_end = int(s.get_length() * s.mix_rate)
	return s


func _ready() -> void:
	_hero = get_tree().get_first_node_in_group("player") as Hero
	for p: Array in (load("res://assets/models/first_valley/layout.json") as JSON).data.stream:
		_line.append(Vector2(p[0], p[1]))
	_wind.stream = looped("wind.wav")
	_birds.stream = looped("birds.wav")
	_birds.volume_db = -19.0
	_stream.stream = looped("stream.wav")
	_stream.unit_size = 5.0
	_stream.max_distance = 45.0
	_stream.volume_db = -11.0
	_fall.stream = _stream.stream
	_fall.unit_size = 8.0
	_fall.max_distance = 60.0
	_fall.volume_db = -5.0
	_fall.pitch_scale = 0.8
	_steps.volume_db = -17.0
	_splash.volume_db = -13.0
	_steps.stream = _pick(["step1.wav", "step2.wav", "step3.wav", "step4.wav"])
	_splash.stream = _pick(["splash1.wav", "splash2.wav", "splash3.wav"])
	for p: Node in [_wind, _birds, _stream, _fall, _steps, _splash]:
		add_child(p)
	_fall.position = Vector3(57.5, 3.5, -19.5)
	for p: Node in [_wind, _birds, _stream, _fall]:
		p.call("play")


func _pick(files: Array) -> AudioStreamRandomizer:
	var r := AudioStreamRandomizer.new()
	for f: String in files:
		r.add_stream(-1, load(DIR + f) as AudioStream)
	r.random_pitch = 1.12
	r.random_volume_offset_db = 2.0
	return r


func _physics_process(_delta: float) -> void:
	if not is_instance_valid(_hero):
		return
	var p := _hero.global_position
	var flat := Vector2(p.x, p.z)
	var best := INF
	for i in _line.size() - 1:
		var q := Geometry2D.get_closest_point_to_segment(flat, _line[i], _line[i + 1])
		if flat.distance_squared_to(q) < best:
			best = flat.distance_squared_to(q)
			_stream.position = Vector3(q.x, p.y, q.y)
	_wind.volume_db = lerpf(_wind.volume_db, remap(clampf(p.y, 5.0, 13.0), 5.0, 13.0, -24.0, -14.0), 0.02)
	var moved := Vector2(p.x - _last.x, p.z - _last.z).length()
	_last = p
	if moved > 1.0 or not _hero.is_on_floor() or _hero.state == Hero.State.DODGE:
		return
	_walked += moved
	if _walked > (2.4 if _hero.is_sprinting() else 1.9):
		_walked = 0.0
		if best < 3.2 * 3.2:
			_splash.play()
		else:
			_steps.play()
