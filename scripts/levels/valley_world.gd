@tool
class_name ValleyWorld
extends Node3D
## Builds the valley from layout.json: the faceted ground, thousands of plants and rocks (drawn in
## batches), what is solid, and the invisible edge of the walkable land.
##
## layout.json is written by tools/blender/build_first_valley.py. Nothing made here is saved in the
## scene; it is rebuilt on load, in the editor too, so the level looks right while editing it.
##
## Nodes in the group "on_ground" are set down on the ground, so people and props can be moved
## around in the editor without caring about their height.

const DIR := "res://assets/models/first_valley/"
const CHUNK := 32.0           ## Plants are batched per square of this size, so far ones can be skipped.
const WORLD_LAYER := 1
const BOUNDARY_LAYER := 8     ## Stops walkers, not the camera (tree trunks, bushes, the edge).
## How far each kind of plant is drawn, in meters. Unlisted: always.
const DRAW_DISTANCE := {"asphodel": 75.0, "flower": 55.0, "barley": 85.0, "palm": 110.0, "reed": 110.0}
const NO_SHADOW: Array[String] = ["flower", "asphodel", "grass"]

@export var ground_material: Material
@export var grass_tufts := 52000

var _size := 0
var _cell := 1.0
var _heights := PackedFloat32Array()


func _ready() -> void:
	var data: Dictionary = (load(DIR + "layout.json") as JSON).data
	_size = data.size
	_cell = data.cell
	_heights = PackedFloat32Array(data.heights)
	_build_ground()
	for kind: String in data.items:
		_scatter(kind, data.items[kind])
	if DisplayServer.get_name() != "headless":
		_grow_grass()
	if not Engine.is_editor_hint():
		_build_colliders(data)
	for node in get_tree().get_nodes_in_group("on_ground"):
		var n := node as Node3D
		n.global_position.y = height(n.global_position.x, n.global_position.z)


## Height of the ground, exactly on the facets.
func height(x: float, z: float) -> float:
	var fx := clampf(x / _cell + (_size - 1) * 0.5, 0.0, _size - 1.001)
	var fz := clampf(z / _cell + (_size - 1) * 0.5, 0.0, _size - 1.001)
	var i := int(fx)
	var j := int(fz)
	var u := fx - i
	var v := fz - j
	var a := _heights[j * _size + i]
	var b := _heights[j * _size + i + 1]
	var c := _heights[(j + 1) * _size + i]
	var d := _heights[(j + 1) * _size + i + 1]
	if (i + j) % 2 == 0:
		return a + (b - a) * u + (d - b) * v if u >= v else a + (d - c) * u + (c - a) * v
	return a + (b - a) * u + (c - a) * v if u + v <= 1.0 else d + (c - d) * (1.0 - u) + (b - d) * (1.0 - v)


func _corner(i: int, j: int) -> Vector3:
	var half := (_size - 1) * 0.5
	return Vector3((i - half) * _cell, _heights[j * _size + i], (j - half) * _cell)


func _build_ground() -> void:
	var rng := RandomNumberGenerator.new()
	rng.seed = 1
	var verts := PackedVector3Array()
	var normals := PackedVector3Array()
	var colors := PackedColorArray()
	for j in _size - 1:
		for i in _size - 1:
			var a := _corner(i, j)
			var b := _corner(i + 1, j)
			var c := _corner(i, j + 1)
			var d := _corner(i + 1, j + 1)
			# Godot's front faces wind clockwise.
			var tris := [a, b, d, a, d, c] if (i + j) % 2 == 0 else [a, b, c, b, d, c]
			for t in 2:
				var p: Vector3 = tris[t * 3]
				var q: Vector3 = tris[t * 3 + 1]
				var r: Vector3 = tris[t * 3 + 2]
				var n := (r - p).cross(q - p).normalized()
				var tint := Color(rng.randf(), 0, 0)
				verts.append_array([p, q, r])
				normals.append_array([n, n, n])
				colors.append_array([tint, tint, tint])
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = verts
	arrays[Mesh.ARRAY_NORMAL] = normals
	arrays[Mesh.ARRAY_COLOR] = colors
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	mesh.surface_set_material(0, ground_material)
	var view := MeshInstance3D.new()
	view.name = "Ground"
	view.mesh = mesh
	add_child(view)
	if Engine.is_editor_hint():
		return
	var shape := ConcavePolygonShape3D.new()
	shape.set_faces(verts)
	var body := _body("GroundBody", WORLD_LAYER)
	_add_shape(body, shape, Transform3D.IDENTITY)


# --- Plants and rocks ---------------------------------------------------------------------

func _mesh_of(kind: String) -> Mesh:
	var scene := (load(DIR + kind + ".glb") as PackedScene).instantiate()
	var mesh := (scene.find_children("*", "MeshInstance3D")[0] as MeshInstance3D).mesh
	scene.free()
	return mesh


## One batch per kind and map square. items: [x, y, z, yaw, scale] each.
func _scatter(kind: String, items: Array) -> void:
	var chunks := {}
	for it: Array in items:
		var key := Vector2i(floori(it[0] / CHUNK), floori(it[2] / CHUNK))
		var xf := Transform3D(Basis(Vector3.UP, it[3]).scaled(Vector3.ONE * float(it[4])), Vector3(it[0], it[1], it[2]))
		if not chunks.has(key):
			chunks[key] = [] as Array[Transform3D]
		chunks[key].append(xf)
	_add_batches(kind, chunks)


func _add_batches(kind: String, chunks: Dictionary) -> void:
	var mesh := _mesh_of(kind)
	for key: Vector2i in chunks:
		var list: Array[Transform3D] = chunks[key]
		var center := Vector3((key.x + 0.5) * CHUNK, 0, (key.y + 0.5) * CHUNK)
		var mm := MultiMesh.new()
		mm.transform_format = MultiMesh.TRANSFORM_3D
		mm.mesh = mesh
		mm.instance_count = list.size()
		for i in list.size():
			mm.set_instance_transform(i, Transform3D(list[i].basis, list[i].origin - center))
		var view := MultiMeshInstance3D.new()
		view.multimesh = mm
		view.position = center
		var far: float = DRAW_DISTANCE.get(kind, 0.0)
		if far > 0.0:
			view.visibility_range_end = far + CHUNK * 0.7
		if kind in NO_SHADOW:
			view.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		add_child(view)


## Grass everywhere that is not path, water, field or steep rock.
func _grow_grass() -> void:
	var mask := (load(DIR + "ground_mask.png") as Texture2D).get_image()
	if mask.is_compressed():
		mask.decompress()
	var rng := RandomNumberGenerator.new()
	rng.seed = 5
	var noise := FastNoiseLite.new()
	noise.frequency = 0.035
	var chunks := {}
	for k in grass_tufts:
		var x := rng.randf_range(-92.0, 104.0)
		var z := rng.randf_range(-108.0, 108.0)
		if noise.get_noise_2d(x, z) < rng.randf_range(-0.55, 0.12):
			continue
		var c := mask.get_pixel(clampi(int((x + 128.0) * 4.0), 0, 1023), clampi(int((z + 128.0) * 4.0), 0, 1023))
		if c.r > 0.3 or c.g > 0.3 or c.b > 0.3:
			continue
		var y := height(x, z)
		if absf(height(x + 0.7, z) - y) + absf(height(x, z + 0.7) - y) > 0.8:
			continue
		var key := Vector2i(floori(x / CHUNK), floori(z / CHUNK))
		if not chunks.has(key):
			chunks[key] = [] as Array[Transform3D]
		var s := rng.randf_range(0.7, 1.5)
		chunks[key].append(Transform3D(Basis(Vector3.UP, rng.randf() * TAU).scaled(Vector3(s, s, s)), Vector3(x, y - 0.02, z)))
	_add_batches("grass", chunks)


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
