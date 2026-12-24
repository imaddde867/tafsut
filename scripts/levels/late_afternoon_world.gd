class_name LateAfternoonWorld
extends Node3D
## A test, not part of the game: the approved late afternoon picture (docs/visual_identity.md)
## rebuilt as real-time 3D. Every stone and tuft stands exactly where it does in the picture.
##
## places.bin holds the placements as 32-bit floats: 12 per piece (a 3x4 transform, row by row) and
## the ground heights. places.json says which numbers belong to which model.

enum Quality {LOW, MEDIUM, HIGH}

const MODELS := "res://assets/models/late_afternoon_test/"
const TEXTURES := "res://assets/textures/late_afternoon_test/"
const MATERIALS := "res://assets/materials/late_afternoon_test/"
const CHUNK := 8.0                 ## Grass is drawn in squares of this size.
const GROUND_ORIGIN := Vector2(-60.0, 6.0)   ## World x and z of the first ground height.
const GROUND_CELL := 0.4
const FILLER_TUFTS := 26000
const SUN_HEIGHT := deg_to_rad(8.5)
const SUN_RIGHT := deg_to_rad(21.0)          ## Right of the approved view.
const SUN_COLOR := Color(1.0, 0.56, 0.24)    ## Linear.
const SUN_ENERGY := 5.6 / PI
## Two colors and a tip color per plant, linear, from the picture.
const PLANTS := {
	"grass0": [Vector3(0.46, 0.33, 0.10), Vector3(0.60, 0.44, 0.16), Vector3(0.70, 0.50, 0.20)],
	"grass1": [Vector3(0.60, 0.46, 0.20), Vector3(0.70, 0.55, 0.27), Vector3(0.80, 0.64, 0.36)],
	"grass2": [Vector3(0.20, 0.23, 0.065), Vector3(0.33, 0.31, 0.09), Vector3(0.50, 0.42, 0.15)],
	"grass3": [Vector3(0.46, 0.33, 0.10), Vector3(0.60, 0.44, 0.16), Vector3(0.70, 0.50, 0.20)],
	"diss": [Vector3(0.30, 0.30, 0.10), Vector3(0.46, 0.40, 0.16), Vector3(0.66, 0.54, 0.27)],
	"palm": [Vector3(0.10, 0.17, 0.055), Vector3(0.17, 0.22, 0.08), Vector3(0.20, 0.26, 0.11)],
}

var _numbers := PackedFloat32Array()
var _heights := PackedFloat32Array()
var _columns := 0
var _rows := 0
var _plant_materials: Array[ShaderMaterial] = []
var _near_grass: Array[GeometryInstance3D] = []
var _far_grass: Array[GeometryInstance3D] = []
var _grass_shadows: Array[GeometryInstance3D] = []
var _plants: Array[Array] = []   # bushes and trees: node, near and far swap as shares of full detail
var _meshes := {}   # already opened models, by file and shape
var _environment := Environment.new()
var _sun := DirectionalLight3D.new()


func _ready() -> void:
	var index: Dictionary = (load(MODELS + "places.json") as JSON).data
	_numbers = FileAccess.get_file_as_bytes(MODELS + "places.bin").to_float32_array()
	var ground: Array = index["_height"]
	_columns = ground[1]
	_rows = ground[2]
	_heights = _numbers.slice(int(ground[0]), int(ground[0]) + _columns * _rows)
	_build_light()
	_build_ground()
	for kind: String in index:
		if not kind.begins_with("_"):
			_place(kind, _transforms(index[kind]))
	_fill_grass()
	_place_figures(index["_spots"])
	_numbers.clear()
	_meshes.clear()
	set_quality(Quality.HIGH)


## Height of the ground, in meters.
func height_at(x: float, z: float) -> float:
	var column := clampf((x - GROUND_ORIGIN.x) / GROUND_CELL, 0.0, _columns - 1.001)
	var row := clampf((GROUND_ORIGIN.y - z) / GROUND_CELL, 0.0, _rows - 1.001)
	var i := int(row) * _columns + int(column)
	return lerpf(lerpf(_heights[i], _heights[i + 1], fmod(column, 1.0)),
			lerpf(_heights[i + _columns], _heights[i + _columns + 1], fmod(column, 1.0)), fmod(row, 1.0))


## Bends the grass away from someone standing at this place.
func walk_through_grass(place: Vector3) -> void:
	for material in _plant_materials:
		material.set_shader_parameter("walker", place)


func set_quality(quality: Quality) -> void:
	var high := quality == Quality.HIGH
	var low := quality == Quality.LOW
	var view := get_viewport()
	view.msaa_3d = [Viewport.MSAA_DISABLED, Viewport.MSAA_2X, Viewport.MSAA_4X][quality]
	view.screen_space_aa = Viewport.SCREEN_SPACE_AA_FXAA if low else Viewport.SCREEN_SPACE_AA_DISABLED
	view.scaling_3d_mode = Viewport.SCALING_3D_MODE_FSR if low else Viewport.SCALING_3D_MODE_BILINEAR
	view.scaling_3d_scale = 0.75 if low else 1.0
	RenderingServer.directional_shadow_atlas_set_size([2048, 4096, 8192][quality], true)
	_sun.directional_shadow_max_distance = [70.0, 110.0, 160.0][quality]
	_environment.ssao_enabled = not low
	_environment.ssil_enabled = high
	_environment.volumetric_fog_enabled = not low
	var full_grass: float = [12.0, 20.0, 30.0][quality]
	for grass in _near_grass:
		grass.visibility_range_end = full_grass
	for shadow in _grass_shadows:
		shadow.visibility_range_end = full_grass
	for grass in _far_grass:
		grass.visibility_range_begin = full_grass
	var full_plants: float = [9.0, 14.0, 22.0][quality]
	for plant in _plants:
		var node: GeometryInstance3D = plant[0]
		node.visibility_range_begin = full_plants * float(plant[1])
		node.visibility_range_end = full_plants * float(plant[2])


func _transforms(entry: Array) -> Array[Transform3D]:
	var result: Array[Transform3D] = []
	for i in int(entry[1]):
		var n := _numbers.slice(int(entry[0]) + i * 12, int(entry[0]) + i * 12 + 12)
		result.append(Transform3D(Vector3(n[0], n[4], n[8]), Vector3(n[1], n[5], n[9]),
				Vector3(n[2], n[6], n[10]), Vector3(n[3], n[7], n[11])))
	return result


func _build_light() -> void:
	var toward_sun := Vector3(sin(SUN_RIGHT) * cos(SUN_HEIGHT), sin(SUN_HEIGHT), -cos(SUN_RIGHT) * cos(SUN_HEIGHT))
	_sun.look_at_from_position(Vector3.ZERO, -toward_sun)
	_sun.light_color = SUN_COLOR.linear_to_srgb()
	_sun.light_energy = SUN_ENERGY
	_sun.light_angular_distance = 0.0
	_sun.shadow_enabled = true
	_sun.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_4_SPLITS
	_sun.directional_shadow_split_1 = 0.06
	_sun.directional_shadow_split_2 = 0.16
	_sun.directional_shadow_split_3 = 0.42
	_sun.directional_shadow_blend_splits = true
	_sun.shadow_normal_bias = 1.2
	_sun.light_volumetric_fog_energy = 0.4
	add_child(_sun)

	var sky := Sky.new()
	var sky_material := _shader("sky", {"panorama": load(TEXTURES + "sky.hdr"), "sun_direction": toward_sun})
	sky.sky_material = sky_material
	sky.process_mode = Sky.PROCESS_MODE_QUALITY
	_environment.background_mode = Environment.BG_SKY
	_environment.sky = sky
	_environment.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	_environment.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
	_environment.tonemap_mode = Environment.TONE_MAPPER_AGX
	_environment.tonemap_exposure = 1.2
	_environment.adjustment_enabled = true
	_environment.adjustment_contrast = 1.14
	_environment.adjustment_saturation = 1.14
	_environment.adjustment_brightness = 1.05
	_environment.ssao_radius = 1.2
	_environment.ssao_intensity = 2.0
	_environment.ssil_radius = 4.0
	_environment.glow_enabled = true
	_environment.glow_intensity = 0.5
	_environment.glow_bloom = 0.04
	_environment.glow_hdr_threshold = 1.2
	_environment.glow_blend_mode = Environment.GLOW_BLEND_MODE_SCREEN
	# Thin mist only for the shafts of sun between the stones; the haze itself is haze.gdshader.
	_environment.volumetric_fog_density = 0.0015
	_environment.volumetric_fog_albedo = Color(1.0, 0.85, 0.7)
	_environment.volumetric_fog_anisotropy = 0.75
	_environment.volumetric_fog_length = 90.0
	_environment.volumetric_fog_ambient_inject = 0.0
	_environment.volumetric_fog_sky_affect = 0.0
	var world := WorldEnvironment.new()
	world.environment = _environment
	add_child(world)

	var haze := MeshInstance3D.new()
	haze.name = "Haze"
	haze.mesh = QuadMesh.new()
	haze.material_override = _shader("haze", {"sun_direction": toward_sun})
	haze.custom_aabb = AABB(Vector3.ONE * -5000.0, Vector3.ONE * 10000.0)
	haze.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(haze)


func _build_ground() -> void:
	var textures := {}
	for key: String in ["path_albedo", "path_normal"]:
		textures[key] = load(TEXTURES + key + ".jpg")
	textures["grass_albedo"] = load(TEXTURES + "dry_grass_albedo.jpg")
	textures["grass_normal"] = load(TEXTURES + "dry_grass_normal.jpg")
	var near := _add("ground_near", Transform3D.IDENTITY)
	near.material_override = _shader("ground", textures)
	var far := _add("ground_far", Transform3D.IDENTITY)
	far.material_override = _shader("ground", {"far_land": true})
	near.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	far.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF


func _place(kind: String, transforms: Array[Transform3D]) -> void:
	if PLANTS.has(kind):
		_grow(kind, transforms)
	elif kind.begins_with("stone_") or kind in ["trunk", "fire_pit"]:
		for t in transforms:
			_make_solid(_add(kind, t))
	elif kind.begins_with("bush_"):
		var leaves := _mesh("bush_0").surface_get_material(0)
		for lighter: String in ["bush_mid", "bush_far"]:   # their files hold only the shape
			_mesh(lighter).surface_set_material(0, leaves)
		for t in transforms:
			_plant([kind, "bush_mid", "bush_far"], [1.0, 3.0], t, 40.0)
	elif kind == "olive":   # the light tree's file leaves out the bark picture
		_mesh("olive_far").surface_set_material(0, _mesh("olive").surface_get_material(0))
		for t in transforms:
			_plant(["olive", "olive_far"], [2.2], t, 0.0)
	else:   # pebbles, small rocks, dry branches: several shapes per file, one batch per shape
		var file := "rocks"
		if kind.contains("branches"):
			file = "branches"
		elif kind.contains("namaqualand_rocks"):
			file = "pebbles_a"
		elif kind.contains("namaqualand_stones"):
			file = "pebbles_b"
		_batch(_mesh(file, kind), transforms, Vector3.ZERO)


## The picture only has grass where its camera looks. This adds the rest, so one can look back.
func _fill_grass() -> void:
	var random := RandomNumberGenerator.new()
	random.seed = 7
	var added := {"grass0": [] as Array[Transform3D], "grass1": [] as Array[Transform3D], "grass2": [] as Array[Transform3D]}
	for i in FILLER_TUFTS:
		var x := random.randf_range(-54.0, 54.0)
		var z := random.randf_range(-80.0, 5.8)
		var picture_edge := 3.0 + 0.85 * maxf(-z, 0.0)
		var in_picture := absf(x) < picture_edge and z < 3.0 and z > -59.0
		var on_path := absf(x - 1.1 * sin(-z * 0.16) - 0.2) < 1.5
		if in_picture or on_path:
			continue
		var kind: String = ["grass0", "grass0", "grass1", "grass2"][random.randi() % 4]
		var turn := Basis(Vector3.UP, random.randf_range(-0.5, 0.5)).scaled(Vector3.ONE * random.randf_range(0.8, 1.35))
		added[kind].append(Transform3D(turn, Vector3(x, height_at(x, z) - 0.01, z)))
	for kind: String in added:
		_grow(kind, added[kind])


## Plants are drawn in squares: full tufts near the eye, much lighter ones further away.
func _grow(kind: String, transforms: Array[Transform3D]) -> void:
	var colors: Array = PLANTS[kind]
	var material := _shader("plant", {"color_a": colors[0], "color_b": colors[1], "color_tip": colors[2],
			"see_through": 0.3 if kind == "palm" else 0.5, "bend": 0.05 if kind == "palm" else 0.22})
	_plant_materials.append(material)
	var is_grass := kind.begins_with("grass")
	var shapes: Array[Mesh] = []
	for i in (3 if is_grass else 2):
		shapes.append(_mesh("%s_%d" % [kind, i]))
	var squares := {}
	for i in transforms.size():
		var place := transforms[i].origin
		var key := Vector3i(floori(place.x / CHUNK), floori(place.z / CHUNK), i % shapes.size())
		if not squares.has(key):
			squares[key] = [] as Array[Transform3D]
		squares[key].append(transforms[i])
	for key: Vector3i in squares:
		var center := Vector3((key.x + 0.5) * CHUNK, 0.0, (key.y + 0.5) * CHUNK)
		center.y = height_at(center.x, center.z)
		var full := _batch(shapes[key.z], squares[key], center)
		full.material_override = material
		if is_grass:
			var box := AABB(Vector3(-0.5, -0.25, -0.5) * (CHUNK + 1.0), Vector3(1.0, 0.6, 1.0) * (CHUNK + 1.0))
			var light := _batch(_mesh(kind + "_far"), squares[key], center)
			light.material_override = material
			light.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			var shadow := _batch(_mesh(kind + "_far"), squares[key], center)
			shadow.material_override = material
			shadow.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_SHADOWS_ONLY
			full.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			for part: GeometryInstance3D in [full, light, shadow]:
				part.custom_aabb = box
			_grass_shadows.append(shadow)
			_near_grass.append(full)
			_far_grass.append(light)


## One bush or tree in several weights, heaviest first. Each lighter one takes over at a multiple of
## the quality's full detail distance. The lightest shape is good enough, and cheap, as a shadow.
func _plant(files: Array[String], swaps: Array[float], where: Transform3D, shadow_reach: float) -> void:
	for i in files.size():
		_let_sun_through(_mesh(files[i]))
		var node := _add(files[i], where)
		node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		_plants.append([node, swaps[i - 1] if i > 0 else 0.0, swaps[i] if i < swaps.size() else 0.0])
	var shadow := _add(files[-1], where)
	shadow.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_SHADOWS_ONLY
	shadow.visibility_range_end = shadow_reach


## Leaves glow a little when the low sun is behind them.
func _let_sun_through(mesh: Mesh) -> void:
	for i in mesh.get_surface_count():
		var material := mesh.surface_get_material(i) as StandardMaterial3D
		if material and material.cull_mode == BaseMaterial3D.CULL_DISABLED:
			material.backlight_enabled = true
			material.backlight = Color(0.22, 0.2, 0.06)
			material.metallic_specular = 0.2


func _batch(mesh: Mesh, transforms: Array[Transform3D], center: Vector3) -> MultiMeshInstance3D:
	var multimesh := MultiMesh.new()
	multimesh.transform_format = MultiMesh.TRANSFORM_3D
	multimesh.mesh = mesh
	multimesh.instance_count = transforms.size()
	for i in transforms.size():
		multimesh.set_instance_transform(i, transforms[i].translated(-center))
	var node := MultiMeshInstance3D.new()
	node.multimesh = multimesh
	node.position = center
	add_child(node)
	return node


func _place_figures(spots: Dictionary) -> void:
	var giant := _figure_transform(spots["giant"])
	var scene := (load(MODELS + "giant.glb") as PackedScene).instantiate() as Node3D
	scene.transform = giant.scaled_local(Vector3.ONE * float(spots["giant"][2]))
	add_child(scene)
	var traveller := _figure_transform(spots["hero"])
	_add("traveller_body", traveller)
	var cloak := _add("traveller_cloak", traveller)
	var wool := cloak.mesh.surface_get_material(0) as BaseMaterial3D
	cloak.material_override = _shader("cloth", {"albedo_texture": wool.albedo_texture, "normal_texture": wool.normal_texture})
	var body := StaticBody3D.new()
	var shape := CollisionShape3D.new()
	var capsule := CapsuleShape3D.new()
	capsule.radius = 0.4
	shape.shape = capsule
	body.add_child(shape)
	body.position = traveller.origin + Vector3.UP * 0.9
	add_child(body)


## The figures were placed in Blender, where z is up.
func _figure_transform(spot: Array) -> Transform3D:
	var p: Array = spot[0]
	return Transform3D(Basis(Vector3.UP, float(spot[1])), Vector3(p[0], p[2], -float(p[1])))


func _make_solid(piece: MeshInstance3D) -> void:
	var body := StaticBody3D.new()
	var shape := CollisionShape3D.new()
	shape.shape = piece.mesh.create_convex_shape(true, true)
	body.add_child(shape)
	piece.add_child(body)


func _add(file: String, where: Transform3D) -> MeshInstance3D:
	var node := MeshInstance3D.new()
	node.mesh = _mesh(file)
	node.transform = where
	add_child(node)
	return node


## The mesh in a model file: the named one, or the only one.
func _mesh(file: String, shape := "") -> Mesh:
	var key := file + "/" + shape
	if not _meshes.has(key):
		_meshes[key] = _find_mesh(file, shape)
	return _meshes[key]


func _find_mesh(file: String, shape: String) -> Mesh:
	var scene := (load(MODELS + file + ".glb") as PackedScene).instantiate()
	var found: Mesh = null
	for node in scene.find_children("*", "MeshInstance3D", true, false):
		if shape.is_empty() or String(node.name) == shape:
			found = (node as MeshInstance3D).mesh
			break
	scene.free()
	assert(found != null, "No mesh %s in %s" % [shape, file])
	return found


func _shader(file: String, parameters: Dictionary) -> ShaderMaterial:
	var material := ShaderMaterial.new()
	material.shader = load(MATERIALS + file + ".gdshader")
	for key: String in parameters:
		material.set_shader_parameter(key, parameters[key])
	return material
