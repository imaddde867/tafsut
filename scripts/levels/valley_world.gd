@tool
class_name ValleyWorld
extends Node3D
## Builds the valley's nature from what tools/look/build_land.py wrote: the ground, the country up to
## the horizon, grass, plants, trees, stones, water, what is solid, and the invisible edge of the
## walkable land. Nothing made here is saved in the scene; it is rebuilt on load, in the editor too.
##
## Nodes in the group "on_ground" are set down on the ground, so people and props can be moved
## around in the editor without caring about their height.

const LAND := "res://assets/models/valley/land/"
const NATURE := "res://assets/models/valley/nature/"
const SCANS := "res://assets/models/late_afternoon_test/"   ## Shared with the test scene of the look.
const SHADERS := "res://assets/shaders/look/"
const TEXTURES := "res://assets/textures/look/"
const TEST_TEXTURES := "res://assets/textures/late_afternoon_test/"
const WORLD_LAYER := 1
const BOUNDARY_LAYER := 8     ## Stops walkers, not the camera (tree trunks, bushes, the edge).

const GROUND_LAYER := 1 << 9  ## Picture layer of the ground alone, for footprints.
const GROUND_PIECE := 32      ## The ground is drawn in squares of this many meters.
const GRASS_SQUARE := 12.0
const PLANT_SQUARE := 32.0
## Tufts per square meter where the grass is thickest, and how far each kind reaches, by quality.
const TALL_GRASS := 13.0
const SHORT_GRASS := 15.0
const FULL_GRASS := [6.5, 12.0, 19.0]       ## Up to here every blade is drawn, then light tufts take over.
const LIGHT_GRASS := [32.0, 46.0, 62.0]
const SPARSE_GRASS := [85.0, 125.0, 170.0]  ## A sixth of the tufts, larger, for the look over the land.
const SHORT_GRASS_END := [18.0, 26.0, 36.0]
const GRASS_SHADOWS := [0.0, 20.0, 34.0]
## Bushes and trees come in four weights. Each stops here (meters, for a plant of size 1) and the next takes over.
const SWAPS := [9.0, 26.0, 75.0]
const SWAP_SCALE := [0.6, 1.0, 1.5]
## Placed plants: two or more shapes, two colors, tip color, how far they are drawn.
const PLANTS := {
	"palm": {"shapes": ["palm_0", "palm_1"], "from": SCANS, "a": Vector3(0.10, 0.17, 0.055), "b": Vector3(0.17, 0.22, 0.08), "tip": Vector3(0.20, 0.26, 0.11), "bend": 0.05, "far": 110.0},
	"diss": {"shapes": ["diss_0", "diss_1"], "from": SCANS, "a": Vector3(0.30, 0.30, 0.10), "b": Vector3(0.46, 0.40, 0.16), "tip": Vector3(0.66, 0.54, 0.27), "bend": 0.22, "far": 130.0},
	"reed": {"shapes": ["reed_0", "reed_1"], "from": NATURE, "a": Vector3(0.22, 0.27, 0.08), "b": Vector3(0.38, 0.36, 0.13), "tip": Vector3(0.55, 0.46, 0.20), "ear": Vector3(0.17, 0.085, 0.035), "bend": 0.10, "far": 130.0},
	"barley": {"shapes": ["barley_0", "barley_1"], "from": NATURE, "a": Vector3(0.55, 0.42, 0.16), "b": Vector3(0.66, 0.50, 0.20), "tip": Vector3(0.78, 0.60, 0.28), "ear": Vector3(0.80, 0.58, 0.27), "bend": 0.20, "far": 90.0},
}
## Scanned stones and wood lying about: the file, and how far they are drawn.
const SCATTER := {"rock": ["rocks", 0.0], "pebble": ["pebbles_a", 38.0], "branch": ["branches", 60.0]}

var _size := 0
var _cell := 1.0
var _heights := PackedFloat32Array()
var _height_texture: ImageTexture
var _cover: Image
var _mask: Image
var _meshes := {}
var _grass: Array[Array] = []     ## [node, where it starts by quality, where it ends by quality]
var _woods: Array[Array] = []     ## [node, weight 0-3, size]
var _fading: Array[Array] = []    ## [grass material, where it ends by quality]


func _ready() -> void:
	var data: Dictionary = (load(LAND + "layout.json") as JSON).data
	_size = data.size
	_cell = data.cell
	_heights = FileAccess.get_file_as_bytes(LAND + "heights.bin").to_float32_array()
	assert(_heights.size() == _size * _size, "heights.bin does not fit layout.json")
	if DisplayServer.get_name() != "headless":
		_draw(data)
	if not Engine.is_editor_hint():
		_build_colliders(data)
	for node in get_tree().get_nodes_in_group("on_ground"):
		var n := node as Node3D
		n.global_position.y = height(n.global_position.x, n.global_position.z)
	add_to_group("look_listener")
	var look := get_tree().get_first_node_in_group("valley_look") as ValleyLook
	set_quality(look.quality if look else ValleyLook.Quality.HIGH)


## Height of the ground, in meters.
func height(x: float, z: float) -> float:
	var fx := clampf(x / _cell + (_size - 1) * 0.5, 0.0, _size - 1.001)
	var fz := clampf(z / _cell + (_size - 1) * 0.5, 0.0, _size - 1.001)
	var i := int(fz) * _size + int(fx)
	var u := fx - int(fx)
	return lerpf(lerpf(_heights[i], _heights[i + 1], u), lerpf(_heights[i + _size], _heights[i + _size + 1], u), fz - int(fz))


## What one walks on here: "path", "grass", "mud" or "stone". For the sound of steps.
func surface(x: float, z: float) -> StringName:
	if _mask == null:
		_mask = _picture("ground_mask")
	var c := _mask.get_pixel(clampi(int((x + 128.0) * 4.0), 0, 1023), clampi(int((z + 128.0) * 4.0), 0, 1023))
	if c.r > 0.5 and c.b > 0.5:
		return &"stone"
	if c.g > 0.5 or c.b > 0.5:
		return &"mud"
	return &"path" if c.r > 0.4 else &"grass"


func set_quality(quality: int) -> void:
	for g in _grass:
		var node := g[0] as GeometryInstance3D
		node.visibility_range_begin = g[1][quality]
		node.visibility_range_end = maxf(g[2][quality], 0.01)
	for f in _fading:
		(f[0] as ShaderMaterial).set_shader_parameter("fade_out", f[1][quality])
	for w in _woods:
		var node := w[0] as GeometryInstance3D
		var reach: float = SWAP_SCALE[quality] * w[2]
		node.visibility_range_begin = SWAPS[w[1] - 1] * reach if w[1] > 0 else 0.0
		node.visibility_range_end = SWAPS[w[1]] * reach if w[1] < 3 else 0.0


# --- Ground and water ---------------------------------------------------------------------

func _draw(data: Dictionary) -> void:
	_height_texture = ImageTexture.create_from_image(Image.create_from_data(_size, _size, false, Image.FORMAT_RF, _heights.to_byte_array()))
	_cover = _picture("ground_cover")
	var land := _land_material()
	_build_ground(land)
	var country := _add(_mesh(LAND + "country.glb"), Transform3D.IDENTITY)
	country.name = "Country"
	country.material_override = land
	country.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var sea := PlaneMesh.new()
	sea.size = Vector2(9000, 9000)
	var sea_view := _add(sea, Transform3D(Basis.IDENTITY, Vector3(0, -13.0, 0)))
	sea_view.name = "Sea"
	sea_view.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	sea_view.material_override = _material("sea", {})
	var stream := _add(_mesh(LAND + "water.glb"), Transform3D.IDENTITY)
	stream.name = "Stream"
	stream.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	stream.material_override = _material("stream", {})
	stream.material_override.render_priority = -10   # before the haze, so the haze lies over it
	_set_stones(data)
	_grow_grass()
	_plant_all(data.items)
	_plant_far(data.distant)
	_press_footprints(data.footprints)
	_meshes.clear()


func _picture(file: String) -> Image:
	var image := (load(LAND + file + ".png") as Texture2D).get_image()
	if image.is_compressed():
		image.decompress()
	return image


func _land_material() -> ShaderMaterial:
	var values := {"ground_mask": load(LAND + "ground_mask.png"), "ground_cover": load(LAND + "ground_cover.png"), "furrow_turn": 0.28}
	for part: String in ["albedo", "normal"]:
		values["grass_" + part] = load(TEST_TEXTURES + "dry_grass_%s.jpg" % part)
		values["path_" + part] = load(TEST_TEXTURES + "path_%s.jpg" % part)
		for kind: String in ["mud", "floor", "rock"]:
			values[kind + "_" + part] = load(TEXTURES + "%s_%s.jpg" % [kind, part])
	return _material("land", values)


func _build_ground(material: Material) -> void:
	var half := (_size - 1) / 2
	var body_mesh: Array[ArrayMesh] = []
	for pz in range(0, _size - 1, GROUND_PIECE):
		for px in range(0, _size - 1, GROUND_PIECE):
			var verts := PackedVector3Array()
			var normals := PackedVector3Array()
			var indices := PackedInt32Array()
			for j in GROUND_PIECE + 1:
				for i in GROUND_PIECE + 1:
					var x := px + i
					var z := pz + j
					verts.append(Vector3((x - half) * _cell, _heights[z * _size + x], (z - half) * _cell))
					var west := _heights[z * _size + maxi(x - 1, 0)]
					var east := _heights[z * _size + mini(x + 1, _size - 1)]
					var north := _heights[maxi(z - 1, 0) * _size + x]
					var south := _heights[mini(z + 1, _size - 1) * _size + x]
					normals.append(Vector3(west - east, 2.0 * _cell, north - south).normalized())
					if i < GROUND_PIECE and j < GROUND_PIECE:
						var a := j * (GROUND_PIECE + 1) + i
						var c := a + GROUND_PIECE + 1
						indices.append_array([a, a + 1, c, a + 1, c + 1, c])
			var arrays := []
			arrays.resize(Mesh.ARRAY_MAX)
			arrays[Mesh.ARRAY_VERTEX] = verts
			arrays[Mesh.ARRAY_NORMAL] = normals
			arrays[Mesh.ARRAY_INDEX] = indices
			var mesh := ArrayMesh.new()
			mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
			body_mesh.append(mesh)
	for mesh in body_mesh:
		var view := _add(mesh, Transform3D.IDENTITY)
		view.name = "Ground"
		view.layers |= GROUND_LAYER
		view.material_override = material


# --- Stones -------------------------------------------------------------------------------

func _set_stones(data: Dictionary) -> void:
	for s: Array in data.stones:
		var t := Transform3D(Vector3(s[1], s[5], s[9]), Vector3(s[2], s[6], s[10]), Vector3(s[3], s[7], s[11]), Vector3(s[4], s[8], s[12]))
		_add(_mesh(SCANS + s[0] + ".glb"), t)
	for c: Array in data.cliffs:
		var cliff := _add(_mesh(NATURE + c[0] + ".glb"), Transform3D(Basis(Vector3.UP, c[4]).scaled(Vector3.ONE * float(c[5])), Vector3(c[1], c[2], c[3])))
		cliff.material_override = _cliff_material(c[0])


func _cliff_material(kind: String) -> StandardMaterial3D:
	if not _meshes.has(kind):
		var m := StandardMaterial3D.new()
		m.albedo_texture = load(TEXTURES + kind + "_albedo.jpg")
		m.normal_enabled = true
		m.normal_texture = load(TEXTURES + kind + "_normal.jpg")
		m.roughness = 0.92
		_meshes[kind] = m
	return _meshes[kind]


# --- Grass --------------------------------------------------------------------------------

## The same random square of tufts is laid all over the land. The shader sets each tuft on the ground
## and drops those standing on paths, rock or water, so nothing has to be stored per tuft.
func _grow_grass() -> void:
	var tall := _square_of_tufts(TALL_GRASS, 3, 1.05, 1.7)
	var short := _square_of_tufts(SHORT_GRASS, 1, 0.8, 1.35)
	var sparse := _square_of_tufts(TALL_GRASS / 6.0, 1, 1.9, 2.8)
	var kinds := [
		# tall?, file, transforms, starts, ends, only a shadow?
		[true, "grass0_0", tall[0], [0, 0, 0], FULL_GRASS, false],
		[true, "grass1_1", tall[1], [0, 0, 0], FULL_GRASS, false],
		[true, "grass0_2", tall[2], [0, 0, 0], FULL_GRASS, false],
		[true, "grass0_far", tall[0], FULL_GRASS, LIGHT_GRASS, false],
		[true, "grass1_far", tall[1], FULL_GRASS, LIGHT_GRASS, false],
		[true, "grass0_far", tall[2], FULL_GRASS, LIGHT_GRASS, false],
		[true, "grass0_far", sparse[0], LIGHT_GRASS, SPARSE_GRASS, false],
		[true, "grass0_far", tall[0], [0, 0, 0], GRASS_SHADOWS, true],
		[true, "grass1_far", tall[1], [0, 0, 0], GRASS_SHADOWS, true],
		[false, "grass2_0", short[0], [0, 0, 0], FULL_GRASS, false],
		[false, "grass2_far", short[0], FULL_GRASS, SHORT_GRASS_END, false],
	]
	var squares: Array[Vector3] = []   # x, z, 1 = tall + 2 = short
	var half := floori(126.0 / GRASS_SQUARE)
	for j in range(-half, half):
		for i in range(-half, half):
			var best := Color(0, 0, 0)
			for v in 13:
				for u in 13:
					var c := _cover.get_pixel(clampi(int((i + u / 12.0) * GRASS_SQUARE * 4.0) + 512, 0, 1023), clampi(int((j + v / 12.0) * GRASS_SQUARE * 4.0) + 512, 0, 1023))
					best = Color(maxf(best.r, c.r), maxf(best.g, c.g), 0)
			squares.append(Vector3(i, j, (1 if best.r > 0.03 else 0) + (2 if best.g > 0.03 else 0)))
	for k: Array in kinds:
		var pattern := MultiMesh.new()
		pattern.transform_format = MultiMesh.TRANSFORM_3D
		pattern.mesh = _mesh(SCANS + k[1] + ".glb")
		var list: Array[Transform3D] = k[2]
		pattern.instance_count = list.size()
		for i in list.size():
			pattern.set_instance_transform(i, list[i])
		var material := _material("grass", {"tall": k[0], "heights": _height_texture, "ground_cover": load(LAND + "ground_cover.png"),
				"color_a": Vector3(0.46, 0.33, 0.10), "color_b": Vector3(0.60, 0.44, 0.16), "color_tip": Vector3(0.70, 0.50, 0.20)})
		var last: bool = k[4] == SPARSE_GRASS or k[4] == SHORT_GRASS_END or k[5]
		if last:
			_fading.append([material, k[4]])
		for s in squares:
			if int(s.z) & (1 if k[0] else 2) == 0:
				continue
			var node := MultiMeshInstance3D.new()
			node.multimesh = pattern
			node.material_override = material
			node.position = Vector3((s.x + 0.5) * GRASS_SQUARE, 0, (s.y + 0.5) * GRASS_SQUARE)
			node.custom_aabb = _box_of(node.position, GRASS_SQUARE)
			node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_SHADOWS_ONLY if k[5] else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			add_child(node)
			_grass.append([node, k[3], k[4]])


## Evenly spread but never in rows: one tuft somewhere in each little cell. -> one list per shape
func _square_of_tufts(per_meter: float, shapes: int, smallest: float, largest: float) -> Array:
	var rng := RandomNumberGenerator.new()
	rng.seed = 11
	var lists := []
	for i in shapes:
		lists.append([] as Array[Transform3D])
	var n := roundi(GRASS_SQUARE * sqrt(per_meter))
	var step := GRASS_SQUARE / n
	for j in n:
		for i in n:
			var at := Vector3((i + rng.randf()) * step - GRASS_SQUARE * 0.5, 0, (j + rng.randf()) * step - GRASS_SQUARE * 0.5)
			# all lean a little the same way, as the wind has combed them
			var turn := Basis(Vector3.UP, 0.24 + rng.randfn(0.0, 0.9)).scaled(Vector3.ONE * rng.randf_range(smallest, largest))
			lists[rng.randi() % shapes].append(Transform3D(turn, at))
	return lists


func _box_of(center: Vector3, side: float) -> AABB:
	var low := INF
	var high := -INF
	for v in 5:
		for u in 5:
			var h := height(center.x + (u * 0.25 - 0.5) * side, center.z + (v * 0.25 - 0.5) * side)
			low = minf(low, h)
			high = maxf(high, h)
	return AABB(Vector3(-side * 0.5 - 0.6, low - 0.8, -side * 0.5 - 0.6), Vector3(side + 1.2, high - low + 3.2, side + 1.2))


# --- Plants, trees, loose stones --------------------------------------------------------------

func _plant_all(items: Dictionary) -> void:
	for kind: String in PLANTS:
		var p: Dictionary = PLANTS[kind]
		var material := _material("grass", {"planted": true, "color_a": p.a, "color_b": p.b, "color_tip": p.tip, "bend": p.bend,
				"ears": p.has("ear"), "color_ear": p.get("ear", Vector3.ONE), "see_through": 0.3 if kind == "palm" else 0.5})
		var shapes: Array = p.shapes
		for i in shapes.size():
			_batches(_mesh(p.from + shapes[i] + ".glb"), _every(items[kind], i, shapes.size()), p.far, material)
	for kind: String in SCATTER:
		var shapes := _all_meshes(SCANS + SCATTER[kind][0] + ".glb")
		for i in shapes.size():
			_batches(shapes[i], _every(items[kind], i, shapes.size()), SCATTER[kind][1], _dusty(shapes[i]) if kind == "pebble" else null)
	for kind: String in ["bush_0", "bush_1", "bush_2", "olive"]:
		for it: Array in items[kind]:
			var where := _where(it)
			for weight in 4:
				var node := _add(_wood_mesh(kind, weight), where)
				_woods.append([node, weight, float(it[4]) * (1.5 if kind == "olive" else 1.0)])


## Path stones carry the dust of the path.
func _dusty(mesh: Mesh) -> Material:
	var material := mesh.surface_get_material(0).duplicate() as StandardMaterial3D
	material.albedo_color = Color(0.72, 0.62, 0.50)
	return material


func _every(items: Array, first: int, step: int) -> Array[Transform3D]:
	var list: Array[Transform3D] = []
	for i in range(first, items.size(), step):
		list.append(_where(items[i]))
	return list


func _where(item: Array) -> Transform3D:
	return Transform3D(Basis(Vector3.UP, item[3]).scaled(Vector3.ONE * float(item[4])), Vector3(item[0], item[1], item[2]))


func _batches(mesh: Mesh, places: Array[Transform3D], far: float, material: Material) -> void:
	var squares := {}
	for t in places:
		var key := Vector2i(floori(t.origin.x / PLANT_SQUARE), floori(t.origin.z / PLANT_SQUARE))
		if not squares.has(key):
			squares[key] = [] as Array[Transform3D]
		squares[key].append(t)
	for key: Vector2i in squares:
		var list: Array[Transform3D] = squares[key]
		var node := MultiMeshInstance3D.new()
		node.position = list[0].origin
		node.multimesh = MultiMesh.new()
		node.multimesh.transform_format = MultiMesh.TRANSFORM_3D
		node.multimesh.mesh = mesh
		node.multimesh.instance_count = list.size()
		for i in list.size():
			node.multimesh.set_instance_transform(i, list[i].translated(-node.position))
		node.material_override = material
		if far > 0.0:
			node.visibility_range_end = far + PLANT_SQUARE * 0.6
		if mesh.get_aabb().size.y < 0.2:
			node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		add_child(node)


## A bush or tree with its leaves, bark and twigs dressed in our foliage shader.
func _wood_mesh(kind: String, weight: int) -> Mesh:
	var key := "%s_%d" % [kind, weight]
	if not _meshes.has(key + "!"):
		var mesh := _mesh(NATURE + key + ".glb")
		var parts: Array = ["bush"] if kind != "olive" else ["olive_leaf", "olive_bark", "olive_branch"]
		for i in mesh.get_surface_count():
			mesh.surface_set_material(i, _foliage(kind, parts[i]))
		_meshes[key + "!"] = mesh
	return _meshes[key + "!"]


func _foliage(kind: String, part: String) -> ShaderMaterial:
	var key := kind + ":" + part
	if not _meshes.has(key):
		var tints := {"bush_0": Vector3(0.80, 0.86, 0.70), "bush_1": Vector3(1.05, 1.0, 0.75), "bush_2": Vector3(0.9, 1.0, 0.8), "olive": Vector3(1.0, 1.0, 0.92)}
		_meshes[key] = _material("foliage", {"albedo_texture": load(TEXTURES + part + "_albedo.jpg"), "normal_texture": load(TEXTURES + part + "_normal.jpg"),
				"leaf_tint": tints[kind], "leaf_tint_2": tints[kind] * Vector3(1.3, 1.1, 0.7), "sway": 0.03 if kind == "olive" else 0.05})
	return _meshes[key]


## Trees and thickets on the hills all around, in their lightest shape.
func _plant_far(places: Array) -> void:
	var groups := {}
	for p: Array in places:
		var key := "%s %d" % [p[0], floori((atan2(p[1], p[3]) + PI) / TAU * 7.99)]
		if not groups.has(key):
			groups[key] = [] as Array[Transform3D]
		groups[key].append(_where(p.slice(1)))
	for key: String in groups:
		var list: Array[Transform3D] = groups[key]
		var node := MultiMeshInstance3D.new()
		node.multimesh = MultiMesh.new()
		node.multimesh.transform_format = MultiMesh.TRANSFORM_3D
		node.multimesh.mesh = _wood_mesh(key.get_slice(" ", 0), 3)
		node.multimesh.instance_count = list.size()
		for i in list.size():
			node.multimesh.set_instance_transform(i, list[i])
		node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		add_child(node)


## Huge bare feet in the dust of the path. They lie only on the ground, not on whoever walks there.
func _press_footprints(places: Array) -> void:
	for p: Array in places:
		var print_mark := Decal.new()
		print_mark.texture_albedo = load(TEXTURES + "footprint.png")
		print_mark.texture_normal = load(TEXTURES + "footprint_normal.png")
		print_mark.size = Vector3(0.36, 0.8, 0.72)
		print_mark.cull_mask = GROUND_LAYER
		print_mark.albedo_mix = 0.75
		print_mark.position = Vector3(p[0], height(p[0], p[1]), p[1])
		print_mark.rotation.y = p[2]
		if p[3] < 0:   # the left foot is the right one mirrored
			print_mark.scale.x = -1.0
		print_mark.distance_fade_enabled = true
		print_mark.distance_fade_begin = 28.0
		print_mark.distance_fade_length = 8.0
		add_child(print_mark)


# --- Small helpers ------------------------------------------------------------------------

func _add(mesh: Mesh, where: Transform3D) -> MeshInstance3D:
	var node := MeshInstance3D.new()
	node.mesh = mesh
	node.transform = where
	add_child(node)
	return node


func _mesh(path: String) -> Mesh:
	return _all_meshes(path)[0]


func _all_meshes(path: String) -> Array[Mesh]:
	if not _meshes.has(path):
		var found: Array[Mesh] = []
		var scene := (load(path) as PackedScene).instantiate()
		for node in scene.find_children("*", "MeshInstance3D", true, false):
			found.append((node as MeshInstance3D).mesh)
		scene.free()
		_meshes[path] = found
	return _meshes[path]


func _material(shader: String, values: Dictionary) -> ShaderMaterial:
	var material := ShaderMaterial.new()
	material.shader = load(SHADERS + shader + ".gdshader")
	for key: String in values:
		material.set_shader_parameter(key, values[key])
	return material


# --- What is solid ------------------------------------------------------------------------

func _body(title: String, layer: int) -> StaticBody3D:
	var body := StaticBody3D.new()
	body.name = title
	body.collision_layer = layer
	body.collision_mask = 0
	add_child(body)
	return body


func _add_shape(body: StaticBody3D, shape: Shape3D, xf: Transform3D) -> void:
	var c := CollisionShape3D.new()
	c.shape = shape
	c.transform = xf
	body.add_child(c)


func _build_colliders(data: Dictionary) -> void:
	var land := HeightMapShape3D.new()
	land.map_width = _size
	land.map_depth = _size
	land.map_data = _heights
	_add_shape(_body("GroundBody", WORLD_LAYER), land, Transform3D(Basis.from_scale(Vector3(_cell, 1, _cell)), Vector3.ZERO))
	var solid := _body("Solid", WORLD_LAYER)
	for b: Array in data.solid:  # x, y, z, yaw, size
		var box := BoxShape3D.new()
		box.size = Vector3(b[4], b[5], b[6])
		_add_shape(solid, box, Transform3D(Basis(Vector3.UP, b[3]), Vector3(b[0], b[1], b[2])))
	var soft := _body("Soft", BOUNDARY_LAYER)
	for s: Array in data.soft:  # x, y, z, radius, height
		var cyl := CylinderShape3D.new()
		cyl.radius = s[3]
		cyl.height = s[4]
		_add_shape(soft, cyl, Transform3D(Basis.IDENTITY, Vector3(s[0], s[1] + s[4] * 0.5, s[2])))
	var edge := _body("Edge", BOUNDARY_LAYER)
	var pts: Array = data.boundary
	for i in pts.size():
		var a := Vector3(pts[i][0], 5.0, pts[i][1])
		var b := Vector3(pts[(i + 1) % pts.size()][0], 5.0, pts[(i + 1) % pts.size()][1])
		var along := b - a
		var wall := BoxShape3D.new()
		wall.size = Vector3(1.0, 40.0, along.length() + 1.0)
		var out := along.normalized().cross(Vector3.UP)
		var mid := (a + b) * 0.5
		if out.dot(mid - Vector3(0, 5, 0)) < 0.0:
			out = -out
		_add_shape(edge, wall, Transform3D(Basis(Vector3.UP, atan2(along.x, along.z)), mid + out * 0.5))
