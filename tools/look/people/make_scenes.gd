extends SceneTree
## Makes the materials and the scene of every person whose model exists in assets/models/people.
##   godot --headless --path . --script res://tools/look/people/make_scenes.gd
## Run it after new models or textures were imported once; then import again, so the models pick their materials up.

const TEXTURES := "res://assets/textures/people/"
const MATERIALS := "res://assets/materials/people/"
const MODELS := "res://assets/models/people/"
const SHADERS := "res://assets/shaders/people/"

## Dyes: undyed and dark natural wool, madder red, ochre from weld and rust, faded indigo.
const UNDYED := Color8(186, 167, 136)
const DARK_WOOL := Color8(74, 55, 42)
const MADDER := Color8(139, 58, 40)
const OCHRE := Color8(158, 114, 64)
const INDIGO := Color8(66, 82, 108)
const WOOL := {
	"wool_shepherd": {"wool": UNDYED, "border": MADDER},
	"wool_watcher": {"wool": OCHRE, "border": DARK_WOOL},
	"wool_watcher_cloak": {"wool": DARK_WOOL, "border": UNDYED, "stripes": Vector4(0.03, 0.045, 0.055, 0.062), "border_strength": 0.6, "felt": true},
	"wool_elder": {"wool": Color8(122, 54, 40), "border": UNDYED, "border_strength": 0.6},
	"wool_elder_shawl": {"wool": Color8(196, 180, 152), "border": MADDER, "stripes": Vector4(0.02, 0.032, 0.038, 0.042)},
	"wool_grinder": {"wool": Color8(178, 126, 66), "border": MADDER},
	"wool_jar_woman": {"wool": INDIGO, "border": UNDYED, "border_strength": 0.75},
	"wool_mender": {"wool": Color8(138, 116, 90), "border": DARK_WOOL},
	"wool_child": {"wool": Color8(190, 172, 142), "border": OCHRE, "stripes": Vector4(0.015, 0.04, 0.046, 0.052)},
	"wool_hero_cloak": {"wool": Color8(31, 46, 78), "border": Color8(22, 32, 54), "stripes": Vector4(0.012, 0.03, 0.5, 0.5), "felt": true, "fuzz": 0.5, "wind": 0.0},
	"wool_hero_tunic": {"wool": Color8(94, 84, 70), "border": Color8(60, 50, 40), "border_strength": 0.6},
	"wool_hero_wraps": {"wool": Color8(110, 96, 76), "border_strength": 0.0},
}
const PEOPLE := {
	"shepherd": {"style": 0, "right_hand": 1}, "watcher": {"style": 0, "gaze": Vector2(0, -2), "wander": 1.3},
	"elder": {"style": 1, "left_hand": 1, "right_hand": 1, "gaze": Vector2(0, -16), "wander": 0.7},
	"grinder": {"style": 2, "gaze": Vector2(0, -34), "wander": 0.8}, "jar_woman": {"style": 0, "left_hand": 2},
	"mender": {"style": 3, "gaze": Vector2(0, -32), "wander": 0.6}, "child": {"style": 4, "gaze": Vector2(0, -6), "wander": 1.6},
}


func _init() -> void:
	DirAccess.make_dir_recursive_absolute(MATERIALS)
	for title: String in WOOL:
		var felt: bool = WOOL[title].get("felt", false)
		var m := _material("wool", title, {
			"weave_normal": "felt_normal.jpg" if felt else "weave_normal.jpg", "weave_shade": "felt_shade.jpg" if felt else "weave_shade.jpg",
			"weave_size": 0.27 if felt else 0.17, "weave_depth": 1.4 if felt else 0.3, "weave_contrast": 0.9 if felt else 0.4})
		for k: String in WOOL[title]:
			if k != "felt":
				m.set_shader_parameter(k, WOOL[title][k])
		ResourceSaver.save(m, MATERIALS + title + ".tres")
	_save(_material("hair", "hair", {"strands": "hair_strands.png"}))
	_save(_material("fur", "fur_curl", {"block": "hair_volume.png", "curl": 1.0}))
	_save(_material("fur", "fur_beard", {"block": "hair_volume.png", "curl": 0.25}))
	_save(_material("hair_cap", "hair_cap", {"strands": "hair_dense.jpg"}))
	_save(_material("goods", "leather", {"shade": "leather_shade.jpg", "normal_texture": "leather_normal.jpg", "roughness": 0.62, "depth": 1.2}))
	_save(_material("goods", "wood", {"shade": "wood_shade.jpg", "normal_texture": "wood_normal.jpg", "roughness": 0.7}))
	_save(_material("goods", "clay", {"shade": "clay_shade.jpg", "normal_texture": "clay_normal.jpg", "roughness": 0.85, "shine": 0.25}))
	_save(_material("goods", "band", {"shade": "weave_shade.jpg", "normal_texture": "weave_normal.jpg", "roughness": 0.92, "shine": 0.15, "tiles": Vector2(1.0, 1.5)}))
	for eye: String in ["eye_dark", "eye_hazel", "eye_old"]:
		var e := StandardMaterial3D.new()
		e.albedo_texture = load(TEXTURES + eye + ".jpg")
		e.vertex_color_use_as_albedo = true   # the shade of the lids
		e.roughness = 0.07
		e.metallic_specular = 0.6
		e.resource_name = eye
		ResourceSaver.save(e, MATERIALS + eye + ".tres")
	var bronze := StandardMaterial3D.new()
	bronze.albedo_color = Color8(150, 104, 58)
	bronze.metallic = 0.9
	bronze.roughness = 0.42
	bronze.resource_name = "bronze"
	ResourceSaver.save(bronze, MATERIALS + "bronze.tres")
	var iron := StandardMaterial3D.new()
	iron.albedo_color = Color8(122, 118, 112)
	iron.metallic = 0.95
	iron.roughness = 0.38
	iron.roughness_texture = load(TEXTURES + "leather_shade.jpg")
	iron.resource_name = "iron"
	ResourceSaver.save(iron, MATERIALS + "iron.tres")
	for number: String in ["04", "05"]:
		if ResourceLoader.exists(TEXTURES + "seat_%s_color.jpg" % number):
			var stone := StandardMaterial3D.new()
			stone.resource_name = "stone_namaqualand_boulder_" + number
			stone.albedo_texture = load(TEXTURES + "seat_%s_color.jpg" % number)
			stone.normal_enabled = true
			stone.normal_texture = load(TEXTURES + "seat_%s_normal.jpg" % number)
			stone.roughness = 0.92
			ResourceSaver.save(stone, MATERIALS + stone.resource_name + ".tres")
			if number == "05":   # the rubbing stone is the same kind of rock, dark from years of hands
				stone.resource_name = "rubber_stone"
				stone.albedo_color = Color(0.62, 0.56, 0.5)
				stone.roughness = 0.75
				ResourceSaver.save(stone, MATERIALS + "rubber_stone.tres")
	for file in DirAccess.get_files_at(MODELS):
		if file.ends_with(".glb"):
			_person(file.get_basename())
	quit()


func _material(shader: String, title: String, values: Dictionary) -> ShaderMaterial:
	var m := ShaderMaterial.new()
	m.shader = load(SHADERS + shader + ".gdshader")
	m.resource_name = title
	for k: String in values:
		m.set_shader_parameter(k, load(TEXTURES + values[k]) if values[k] is String else values[k])
	return m


func _save(m: ShaderMaterial) -> void:
	ResourceSaver.save(m, MATERIALS + m.resource_name + ".tres")


func _person(who: String) -> void:
	if FileAccess.file_exists(TEXTURES + who + "_skin_color.jpg"):
		_save(_material("skin", "skin_" + who, {"color_texture": who + "_skin_color.jpg", "normal_texture": who + "_skin_normal.jpg", "gloss_texture": who + "_skin_gloss.jpg"}))
	# Tell the importer which of our materials belongs to which name in the model.
	var path := MODELS + who + ".glb.import"
	var config := ConfigFile.new()
	if config.load(path) != OK:
		return
	var names := {}
	var model := (load(MODELS + who + ".glb") as PackedScene).instantiate()
	for n in model.find_children("*", "MeshInstance3D", true, false):
		var mesh := (n as MeshInstance3D).mesh
		for i in mesh.get_surface_count():
			var title := mesh.surface_get_material(i).resource_name
			if ResourceLoader.exists(MATERIALS + title + ".tres"):
				names[title] = {"use_external/enabled": true, "use_external/path": MATERIALS + title + ".tres"}
	model.free()
	if not names.is_empty():
		config.set_value("params", "_subresources", {"materials": names})
		config.save(path)
	if not PEOPLE.has(who):
		return
	var root := Node3D.new()
	root.name = who.to_pascal_case()
	root.set_script(load("res://scripts/world/person.gd"))
	for k: String in PEOPLE[who]:
		root.set(k, PEOPLE[who][k])
	var body := (load(MODELS + who + ".glb") as PackedScene).instantiate()
	body.name = "Body"
	root.add_child(body)
	body.owner = root
	var scene := PackedScene.new()
	scene.pack(root)
	ResourceSaver.save(scene, "res://scenes/world/people/%s.tscn" % who)
	root.free()
