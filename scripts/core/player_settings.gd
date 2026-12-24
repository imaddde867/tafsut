class_name PlayerSettings
## What the player chose in the pause menu, kept between games in user://settings.cfg.

const FILE := "user://settings.cfg"
const QUALITY_NAMES: Array[String] = ["Low", "Medium", "High"]
const HOUR_NAMES: Array[String] = ["Day", "Late afternoon", "Night"]

static var quality := 2          ## ValleyLook.Quality
static var volume := 100         ## Percent.
static var mouse := 100          ## Percent of the normal camera speed.
static var _loaded := false


static func read() -> void:
	if _loaded:
		return
	_loaded = true
	var file := ConfigFile.new()
	# Tests run without a screen and must not depend on what someone chose before.
	if DisplayServer.get_name() != "headless" and file.load(FILE) == OK:
		quality = clampi(file.get_value("picture", "quality", quality), 0, 2)
		volume = clampi(file.get_value("sound", "volume", volume), 0, 100)
		mouse = clampi(file.get_value("controls", "mouse", mouse), 20, 300)
	apply_volume()


static func write() -> void:
	apply_volume()
	if DisplayServer.get_name() == "headless":
		return
	var file := ConfigFile.new()
	file.set_value("picture", "quality", quality)
	file.set_value("sound", "volume", volume)
	file.set_value("controls", "mouse", mouse)
	file.save(FILE)


static func apply_volume() -> void:
	AudioServer.set_bus_volume_db(0, linear_to_db(maxf(volume / 100.0, 0.0001)))
	AudioServer.set_bus_mute(0, volume == 0)
