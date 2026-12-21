extends SceneTree
## Einmal-Bake der fixen Karte: erzeugt Mesh-/MultiMesh-/Kollisions-Ressourcen aus assets/map/* und (optional) die Welt-Szene.
## Aufruf (headless):  godot --headless --path godot --script res://tools/bake_world.gd -- [--scene]
##   ohne --scene: nur Ressourcen neu backen (Szene bleibt unangetastet, Editor-Aenderungen bleiben erhalten)
##   mit  --scene: scenes/world/KettleRidge.tscn NEU aufbauen (ueberschreibt Editor-Aenderungen!)
##   mit  --env:   Environment + Materialien neu schreiben (sonst bleiben Editor-Anpassungen erhalten)
## Bewusst GDScript (Dev-Werkzeug, laeuft auch mit der Standard-Edition).

const MAP := "res://assets/map/"
var meta: Dictionary

func _init() -> void:
	var args := OS.get_cmdline_user_args()
	meta = JSON.parse_string(FileAccess.get_file_as_string(MAP + "map.json"))
	var noise := _noise_texture()
	_bake_terrain_core()
	_bake_terrain_far()
	_bake_road()
	_bake_cables()
	_bake_multimeshes()
	if "--scene" in args or "--env" in args or not FileAccess.file_exists("res://assets/env/evening.tres"):
		_save_env()            # sonst NICHT ueberschreiben: Licht/Dunst werden im Editor gepflegt
	if "--scene" in args or "--env" in args or not FileAccess.file_exists("res://assets/env/mat_terrain.tres"):
		_save_materials(noise)
	if "--scene" in args:
		_build_world_scene()
	print("BAKE OK")
	quit()

# ------------------------------------------------------------------ Hilfen
func _heights(file: String, n: int) -> PackedFloat32Array:
	var buf := FileAccess.get_file_as_bytes(MAP + file)
	var h := buf.to_float32_array()
	assert(h.size() == n * n)
	return h

func _grid_mesh(h: PackedFloat32Array, n: int, size: float) -> ArrayMesh:
	var verts := PackedVector3Array(); var nrm := PackedVector3Array(); var uv := PackedVector2Array(); var idx := PackedInt32Array()
	verts.resize(n * n); nrm.resize(n * n); uv.resize(n * n)
	var cell := size / float(n - 1); var half := size * 0.5
	for j in n:
		for i in n:
			var k := j * n + i
			verts[k] = Vector3(-half + i * cell, h[k], -half + j * cell)
			uv[k] = Vector2(float(i) / (n - 1), float(j) / (n - 1))
			var hl := h[j * n + max(i - 1, 0)]; var hr := h[j * n + min(i + 1, n - 1)]
			var hd := h[max(j - 1, 0) * n + i]; var hu := h[min(j + 1, n - 1) * n + i]
			nrm[k] = Vector3(hl - hr, 2.0 * cell, hd - hu).normalized()
	for j in n - 1:
		for i in n - 1:
			var a := j * n + i
			idx.append_array([a, a + 1, a + n, a + 1, a + n + 1, a + n])
	var arr := []; arr.resize(Mesh.ARRAY_MAX)
	arr[Mesh.ARRAY_VERTEX] = verts; arr[Mesh.ARRAY_NORMAL] = nrm; arr[Mesh.ARRAY_TEX_UV] = uv; arr[Mesh.ARRAY_INDEX] = idx
	var m := ArrayMesh.new(); m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
	return m

func _noise_texture() -> NoiseTexture2D:
	var path := "res://assets/env/noise_tile.tres"
	var t := NoiseTexture2D.new(); t.width = 512; t.height = 512; t.seamless = true; t.generate_mipmaps = true
	var fn := FastNoiseLite.new(); fn.noise_type = FastNoiseLite.TYPE_SIMPLEX_SMOOTH; fn.frequency = 0.012; fn.fractal_octaves = 4
	t.noise = fn
	ResourceSaver.save(t, path)
	return load(path)

# ------------------------------------------------------------------ Terrain
func _bake_terrain_core() -> void:
	var n: int = meta["core_n"]; var size: float = meta["core_size"]
	var h := _heights("heights_core.bin", n)
	ResourceSaver.save(_grid_mesh(h, n, size), MAP + "terrain_core.res")
	var shape := HeightMapShape3D.new(); shape.map_width = n; shape.map_depth = n; shape.map_data = h
	ResourceSaver.save(shape, MAP + "terrain_core_collision.res")

func _bake_terrain_far() -> void:
	var n: int = meta["far_n"]; var size: float = meta["far_size"]
	ResourceSaver.save(_grid_mesh(_heights("heights_far.bin", n), n, size), MAP + "terrain_far.res")

# ------------------------------------------------------------------ Weg (Querprofil 9 Punkte: Rand-weich, Spuren dunkel, Mittelstreifen grasig)
func _bake_road() -> void:
	var pts: Array = meta["road"]; var w: float = meta["road_width"]
	var prof := [[-1.0, 0.0], [-0.80, 0.75], [-0.55, 1.0], [-0.38, 1.0], [-0.18, 1.0], [0.0, 1.0], [0.18, 1.0], [0.38, 1.0], [0.55, 1.0], [0.80, 0.75], [1.0, 0.0]]
	var dirt := Color(0.30, 0.22, 0.15); var rut := Color(0.19, 0.14, 0.10); var mid := Color(0.27, 0.30, 0.15); var verge := Color(0.26, 0.25, 0.15)
	var cols := [verge, verge, dirt, rut, dirt, mid, dirt, rut, dirt, verge, verge]
	var verts := PackedVector3Array(); var nrm := PackedVector3Array(); var colr := PackedColorArray(); var idx := PackedInt32Array()
	var pc := prof.size()
	for i in pts.size():
		var p := Vector3(pts[i][0], pts[i][1], pts[i][2])
		var a := Vector3(pts[max(i - 1, 0)][0], 0, pts[max(i - 1, 0)][2]); var b := Vector3(pts[min(i + 1, pts.size() - 1)][0], 0, pts[min(i + 1, pts.size() - 1)][2])
		var t := (b - a).normalized(); var side := Vector3(-t.z, 0, t.x)
		for k in pc:
			var u: float = prof[k][0]
			var crown := 0.04 * (1.0 - u * u)
			var drop := -0.12 if absf(u) > 0.9 else 0.0
			verts.append(p + side * u * w * 0.5 * 1.25 + Vector3(0, crown + drop, 0))
			nrm.append(Vector3.UP)
			var c: Color = cols[k]; c.a = prof[k][1]
			colr.append(c)
	for i in pts.size() - 1:
		for k in pc - 1:
			var a0 := i * pc + k
			idx.append_array([a0, a0 + pc, a0 + 1, a0 + 1, a0 + pc, a0 + pc + 1])
	var arr := []; arr.resize(Mesh.ARRAY_MAX)
	arr[Mesh.ARRAY_VERTEX] = verts; arr[Mesh.ARRAY_NORMAL] = nrm; arr[Mesh.ARRAY_COLOR] = colr; arr[Mesh.ARRAY_INDEX] = idx
	var m := ArrayMesh.new(); m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
	ResourceSaver.save(m, MAP + "road.res")

# ------------------------------------------------------------------ Leitungen (Kettenlinie zwischen Masten -> Kabine)
func _pole_tip(p: Array, side: float) -> Vector3:
	var yaw: float = p[3]
	var off := Vector3(side * 0.55, 7.53, 0).rotated(Vector3.UP, yaw)
	return Vector3(p[0], p[1], p[2]) + off

func _wire(st: SurfaceTool, a: Vector3, b: Vector3, sag: float) -> void:
	var segs := 16; var r := 0.018
	var prev := a
	for s in range(1, segs + 1):
		var t := float(s) / segs
		var p := a.lerp(b, t) - Vector3(0, sag * 4.0 * t * (1.0 - t), 0)
		var d := (p - prev).normalized(); var u := d.cross(Vector3.UP).normalized() * r; var v := d.cross(u).normalized() * r
		var ring0 := [prev + u, prev + v, prev - u]; var ring1 := [p + u, p + v, p - u]
		for k in 3:
			var k2 := (k + 1) % 3
			st.add_vertex(ring0[k]); st.add_vertex(ring1[k]); st.add_vertex(ring0[k2])
			st.add_vertex(ring0[k2]); st.add_vertex(ring1[k]); st.add_vertex(ring1[k2])
		prev = p

func _bake_cables() -> void:
	var poles: Array = meta["poles"]
	var st := SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES)
	for i in poles.size() - 1:
		for side in [-1.0, 1.0]:
			var a := _pole_tip(poles[i + 1], side); var b := _pole_tip(poles[i], side)
			_wire(st, a, b, 0.9)
	var summit: float = meta["summit"]
	_wire(st, _pole_tip(poles[0], 1.0), Vector3(3.45, summit + 10.95, 2.2), 1.2)
	st.generate_normals()
	ResourceSaver.save(st.commit(), MAP + "cables.res")

# ------------------------------------------------------------------ Wald, Felsen, Buesche als MultiMesh
func _mesh_from_glb(path: String) -> Mesh:
	var ps: PackedScene = load(path)
	var inst := ps.instantiate()
	var mi := _find_mesh(inst)
	var m: Mesh = mi.mesh
	inst.free()
	return m

func _find_mesh(n: Node) -> MeshInstance3D:
	if n is MeshInstance3D: return n
	for c in n.get_children():
		var r := _find_mesh(c)
		if r: return r
	return null

func _mm(mesh: Mesh, items: Array, layout: String) -> MultiMesh:
	var mm := MultiMesh.new(); mm.transform_format = MultiMesh.TRANSFORM_3D; mm.mesh = mesh
	mm.instance_count = items.size()
	for i in items.size():
		var it: Array = items[i]
		var x: float; var y: float; var z: float; var rot: float; var sc: float
		if layout == "xyzrs": x = it[0]; y = it[1]; z = it[2]; rot = it[3]; sc = it[4]
		else: x = it[1]; y = it[2]; z = it[3]; rot = it[4]; sc = it[5]
		var b := Basis(Vector3.UP, rot).scaled(Vector3(sc, sc, sc))
		mm.set_instance_transform(i, Transform3D(b, Vector3(x, y, z)))
	return mm

func _bake_multimeshes() -> void:
	var trees: Dictionary = meta["trees"]
	for k in trees.keys():
		ResourceSaver.save(_mm(_mesh_from_glb("res://assets/models/SM_Env_%s.glb" % k), trees[k], "xyzrs"), MAP + "forest_%s.res" % k)
	ResourceSaver.save(_mm(_mesh_from_glb("res://assets/models/SM_Env_BushA.glb"), meta["bushes"], "xyzrs"), MAP + "bushes.res")
	ResourceSaver.save(_mm(_mesh_from_glb("res://assets/models/SM_Env_GrassTuft.glb"), meta["grass"], "xyzrs"), MAP + "grass.res")
	for rk in ["RockA", "RockB"]:
		var items := []
		for r in meta["rocks"]:
			if r[0] == rk: items.append(r)
		ResourceSaver.save(_mm(_mesh_from_glb("res://assets/models/SM_Env_%s.glb" % rk), items, "kxyzrs"), MAP + "rocks_%s.res" % rk)

# ------------------------------------------------------------------ Umgebung + Materialien (als Ressourcen -> im Editor anpassbar)
func _save_env() -> void:
	var sky_mat := ProceduralSkyMaterial.new()
	sky_mat.sky_top_color = Color(0.55, 0.62, 0.80); sky_mat.sky_horizon_color = Color(0.98, 0.76, 0.58)
	sky_mat.sky_curve = 0.12; sky_mat.ground_bottom_color = Color(0.25, 0.27, 0.22); sky_mat.ground_horizon_color = Color(0.93, 0.74, 0.58)
	sky_mat.sun_angle_max = 18.0; sky_mat.sun_curve = 0.08
	var sky := Sky.new(); sky.sky_material = sky_mat
	var env := Environment.new()
	env.background_mode = Environment.BG_SKY; env.sky = sky
	env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY; env.ambient_light_energy = 0.7
	env.tonemap_mode = Environment.TONE_MAPPER_AGX; env.tonemap_exposure = 1.05
	env.fog_enabled = true; env.fog_mode = Environment.FOG_MODE_EXPONENTIAL
	env.fog_light_color = Color(0.90, 0.72, 0.60); env.fog_density = 0.0011; env.fog_sun_scatter = 0.45
	env.fog_aerial_perspective = 0.4; env.fog_sky_affect = 0.15
	env.fog_height = 15.0; env.fog_height_density = 0.004
	env.glow_enabled = true; env.glow_intensity = 0.5; env.glow_bloom = 0.04
	env.ssao_enabled = true; env.ssao_radius = 1.2; env.ssao_intensity = 1.4
	env.adjustment_enabled = true; env.adjustment_saturation = 1.05
	ResourceSaver.save(env, "res://assets/env/evening.tres")

func _save_materials(noise: NoiseTexture2D) -> void:
	var t := ShaderMaterial.new(); t.shader = load("res://assets/shaders/terrain.gdshader")
	t.set_shader_parameter("splat", load(MAP + "splat_core.png")); t.set_shader_parameter("noise_tex", noise)
	ResourceSaver.save(t, "res://assets/env/mat_terrain.tres")
	var r := ShaderMaterial.new(); r.shader = load("res://assets/shaders/road.gdshader"); r.set_shader_parameter("noise_tex", noise)
	ResourceSaver.save(r, "res://assets/env/mat_road.tres")
	var f := ShaderMaterial.new(); f.shader = load("res://assets/shaders/terrain_far.gdshader"); f.set_shader_parameter("noise_tex", noise)
	ResourceSaver.save(f, "res://assets/env/mat_terrain_far.tres")
	var c := StandardMaterial3D.new(); c.albedo_color = Color(0.12, 0.11, 0.10); c.roughness = 0.6
	ResourceSaver.save(c, "res://assets/env/mat_cable.tres")

# ------------------------------------------------------------------ Welt-Szene
func _own(n: Node, root: Node) -> void:
	n.owner = root
	if n.scene_file_path != "":
		return   # instanzierte Unterszene: Kinder gehoeren der Unterszene
	for c in n.get_children():
		_own(c, root)

func _add(parent: Node, n: Node, nm: String) -> Node:
	n.name = nm; parent.add_child(n); return n

func _v3(a: Array) -> Vector3: return Vector3(a[0], a[1], a[2])

func _build_world_scene() -> void:
	var summit: float = meta["summit"]
	var root := Node3D.new(); root.name = "KettleRidge"
	var we := WorldEnvironment.new(); we.environment = load("res://assets/env/evening.tres"); _add(root, we, "WorldEnvironment")
	var sun := DirectionalLight3D.new(); sun.light_color = Color(1.0, 0.78, 0.56); sun.light_energy = 1.35; sun.shadow_enabled = true
	sun.directional_shadow_max_distance = 220.0; sun.rotation_degrees = Vector3(-14.0, -62.0, 0.0); _add(root, sun, "Sun")
	var terrain := _add(root, Node3D.new(), "Terrain")
	var core := MeshInstance3D.new(); core.mesh = load(MAP + "terrain_core.res"); core.material_override = load("res://assets/env/mat_terrain.tres"); _add(terrain, core, "TerrainCore")
	var body := StaticBody3D.new(); _add(terrain, body, "TerrainCollision")
	var cs := CollisionShape3D.new(); cs.shape = load(MAP + "terrain_core_collision.res")
	var cell: float = float(meta["core_size"]) / float(int(meta["core_n"]) - 1); cs.scale = Vector3(cell, 1.0, cell); _add(body, cs, "Shape")
	var far := MeshInstance3D.new(); far.mesh = load(MAP + "terrain_far.res"); far.material_override = load("res://assets/env/mat_terrain_far.tres")
	far.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; _add(terrain, far, "TerrainFar")
	var road := MeshInstance3D.new(); road.mesh = load(MAP + "road.res"); road.material_override = load("res://assets/env/mat_road.tres")
	road.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; _add(terrain, road, "ForestRoad")
	var veg := _add(root, Node3D.new(), "Vegetation")
	for k in ["FirA", "FirB", "FirC"]:
		var mmi := MultiMeshInstance3D.new(); mmi.multimesh = load(MAP + "forest_%s.res" % k); mmi.visibility_range_end = 700.0; _add(veg, mmi, "Forest_" + k)
	var bu := MultiMeshInstance3D.new(); bu.multimesh = load(MAP + "bushes.res"); _add(veg, bu, "Bushes")
	var gr := MultiMeshInstance3D.new(); gr.multimesh = load(MAP + "grass.res"); gr.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; gr.visibility_range_end = 120.0; _add(veg, gr, "GrassTufts")
	for rk in ["RockA", "RockB"]:
		var rm := MultiMeshInstance3D.new(); rm.multimesh = load(MAP + "rocks_%s.res" % rk); _add(veg, rm, "Rocks_" + rk)
	var tower_ps: PackedScene = load("res://scenes/tower/Tower_Ruin.tscn")
	var tower := tower_ps.instantiate(); tower.position = Vector3(0, summit, 0); _add(root, tower, "Tower")
	var props := _add(root, Node3D.new(), "Props")
	var pk: PackedScene = load("res://assets/models/SM_Veh_Pickup.glb")
	var pick := pk.instantiate(); pick.position = _v3(meta["pois"]["pickup_wreck"]); pick.rotation_degrees.y = 35.0; _add(props, pick, "AbesPickup")
	var crate: PackedScene = load("res://assets/models/SM_Prop_SupplyCrate.glb")
	for c in [[-7.5, 7.5, 15.0], [-6.6, 8.4, -10.0]]:
		var ci := crate.instantiate(); ci.position = Vector3(c[0], summit, c[1]); ci.rotation_degrees.y = c[2]; _add(props, ci, "Crate")
	var poles := _add(root, Node3D.new(), "PowerLine")
	var pole_ps: PackedScene = load("res://assets/models/SM_Env_UtilityPole.glb")
	var pi := 0
	for p in meta["poles"]:
		var po := pole_ps.instantiate(); po.position = Vector3(p[0], p[1], p[2]); po.rotation.y = p[3]; _add(poles, po, "Pole%d" % pi); pi += 1
	var cab := MeshInstance3D.new(); cab.mesh = load(MAP + "cables.res"); cab.material_override = load("res://assets/env/mat_cable.tres"); _add(poles, cab, "Cables")
	var fx := _add(root, Node3D.new(), "FX")
	var smoke: PackedScene = load("res://scenes/fx/Smoke_Stage1_Plume.tscn")
	var sm := smoke.instantiate(); sm.position = _v3(meta["pois"]["fire_demo"]); _add(fx, sm, "DemoSmoke")
	var cams := _add(root, Node3D.new(), "Cameras")
	for cn in meta["cameras"].keys():
		var cd: Dictionary = meta["cameras"][cn]
		var cam := Camera3D.new(); cam.fov = cd["fov"]; cam.far = 4000.0
		_add(cams, cam, cn); cam.position = _v3(cd["pos"]); cam.look_at_from_position(_v3(cd["pos"]), _v3(cd["look"]), Vector3.UP)
	(cams.get_node("Cam_Game_Road") as Camera3D).current = true
	var pois := _add(root, Node3D.new(), "POIs")
	for pn in meta["pois"].keys():
		var mk := Marker3D.new(); _add(pois, mk, pn); mk.position = _v3(meta["pois"][pn])
	for c in root.get_children(): _own(c, root)
	var ps := PackedScene.new(); ps.pack(root)
	ResourceSaver.save(ps, "res://scenes/world/KettleRidge.tscn")
	root.free()
