extends SceneTree
## Einmal-Bake der fixen Karte: erzeugt Mesh-/MultiMesh-/Kollisions-Ressourcen aus assets/map/* und (optional) die Welt-Szene.
## Aufruf (headless):  godot --headless --path godot --script res://tools/bake_world.gd -- [--env] [--scene] [--force]
##   ohne Schalter:    nur Ressourcen neu backen (Szene, Environment und Materialien bleiben unangetastet)
##   --env:            Environment (evening.tres) und Materialien (mat_*.tres) aus den Werten unten neu schreiben
##   --scene:          wie --env, dazu scenes/world/KettleRidge.tscn neu aufbauen
##   --only-far:       nur das Fern-Gelaende (terrain_far.res) aus heights_land.bin, nach tools/world/shape_far.py
##   --core-meadow:    nur die Tannen der Uferwiese (tuning.json -> far_land.core_meadow) aus den gebackenen forest_*.res nehmen
##   --brook:          Bach nach tools/world/shape_brook.py: Kern-Gelaende neu, Pflanzen auf neue Hoehe, Tannen am Ufer weg, Wasserband
##   --force:          erst damit ueberschreiben --env/--scene die echten Dateien.
## SCHUTZ: Ohne --force sind --env/--scene ein VERGLEICHSLAUF. Er schreibt nichts nach res://, sondern legt
## evening.tres, mat_*.tres und KettleRidge.tscn nach user://bake_preview/ (Pfad steht in der Ausgabe). Diese Dateien
## zuerst gegen die echten vergleichen (Textdateien, diff); nur wenn der Unterschied gewollt ist, mit --force wiederholen.
## Die Werte unten bilden den von Hand gepflegten Stand vom 21.12.2026 nach (Himmel-Shader sky_stylized, Tiefen-Nebel,
## Materialfarben, Knoten Backdrop und Scatter, verschobene Kamera und Demo-Rauch). Wer evening.tres, mat_*.tres oder
## KettleRidge.tscn von Hand aendert, muss dieselbe Aenderung hier nachtragen, sonst geht sie beim naechsten --force verloren.
## Bewusst GDScript (Dev-Werkzeug). Fuer --scene muss das C#-Projekt gebaut sein (Backdrop.cs, Scatter.cs).

const MAP := "res://assets/map/"
const ENV_DIR := "res://assets/env/"
const SCENE_DIR := "res://scenes/world/"
const PREVIEW_DIR := "user://bake_preview/"

# Handaenderungen an der Szene, die nicht in map.json stehen (Stand KettleRidge.tscn vom 21.12.2026).
const CAM_OVERRIDES := {
	"Cam_Game_Clearing": {"pos": Vector3(-12.5, 33.62, 6.5), "rot_deg": Vector3(20.0, -62.5, 0.0)},
}
const DEMO_SMOKE_POS := Vector3(-330.0, 15.0, -720.0)     # Stufe 1 (nicht mehr am POI fire_demo)
const DEMO_SMOKE2_POS := Vector3(260.0, 13.8, -950.0)     # Stufe 2
const WORLD_SCRIPTS := {"Backdrop": "res://src/World/Backdrop.cs", "Scatter": "res://src/World/Scatter.cs", "FarLand": "res://src/World/FarLand.cs"}

var meta: Dictionary
var env_dir := ENV_DIR        # im Vergleichslauf PREVIEW_DIR
var scene_dir := SCENE_DIR

func _init() -> void:
	var args := OS.get_cmdline_user_args()
	var want_scene := "--scene" in args
	var want_env := want_scene or "--env" in args
	var preview := want_env and not ("--force" in args)
	meta = JSON.parse_string(FileAccess.get_file_as_string(MAP + "map.json"))
	if "--only-far" in args:
		_bake_terrain_far(); print("BAKE OK (Fern-Gelaende)"); quit(); return
	if "--core-meadow" in args:
		_clear_core_meadow(); print("BAKE OK (Uferwiese)"); quit(); return
	if "--brook" in args:
		_bake_brook(); print("BAKE OK (Bach)"); quit(); return
	if preview:
		# Vergleichslauf: nichts in res:// anfassen, auch die gebackenen Ressourcen nicht.
		env_dir = PREVIEW_DIR; scene_dir = PREVIEW_DIR
		DirAccess.make_dir_recursive_absolute(PREVIEW_DIR)
		var noise_path := ENV_DIR + "noise_tile.tres"
		if not FileAccess.file_exists(noise_path) or not FileAccess.file_exists(ENV_DIR + "evening.tres"):
			push_error("Vergleichslauf braucht einen vorhandenen Stand (noise_tile.tres, evening.tres). Erst ohne Schalter backen.")
			quit(1); return
		_save_env()
		_save_materials(load(noise_path))
		var ok := true
		if want_scene:
			ok = _build_world_scene()
		var real := ProjectSettings.globalize_path(PREVIEW_DIR)
		print("BAKE VERGLEICH: geschrieben nach ", real)
		print("  Vergleichen mit godot/assets/env/evening.tres, mat_*.tres", " und godot/scenes/world/KettleRidge.tscn" if want_scene else "")
		print("  Erst wenn der Unterschied gewollt ist: denselben Aufruf mit --force wiederholen (ueberschreibt die echten Dateien).")
		print("BAKE OK (Vergleich)" if ok else "BAKE FEHLER")
		quit(0 if ok else 1); return
	var noise := _noise_texture()
	_bake_terrain_core()
	_bake_terrain_far()
	_bake_road()
	_bake_cables()
	_bake_multimeshes()
	if want_env or not FileAccess.file_exists(ENV_DIR + "evening.tres"):
		_save_env()            # sonst NICHT ueberschreiben: Licht/Dunst werden von Hand gepflegt
	if want_env or not FileAccess.file_exists(ENV_DIR + "mat_terrain.tres"):
		_save_materials(noise)
	if want_scene and not _build_world_scene():
		print("BAKE FEHLER")
		quit(1); return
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
	ResourceSaver.save(_grid_mesh(_heights("heights_land.bin", n), n, size), MAP + "terrain_far.res")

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
	_clear_core_meadow()
	ResourceSaver.save(_mm(_mesh_from_glb("res://assets/models/SM_Env_BushA.glb"), meta["bushes"], "xyzrs"), MAP + "bushes.res")
	ResourceSaver.save(_mm(_mesh_from_glb("res://assets/models/SM_Env_GrassTuft.glb"), meta["grass"], "xyzrs"), MAP + "grass.res")
	for rk in ["RockA", "RockB"]:
		var items := []
		for r in meta["rocks"]:
			if r[0] == rk: items.append(r)
		ResourceSaver.save(_mm(_mesh_from_glb("res://assets/models/SM_Env_%s.glb" % rk), items, "kxyzrs"), MAP + "rocks_%s.res" % rk)

## Tannen in der Uferwiese weglassen. Arbeitet auf dem Rohpuffer, alle anderen Instanzen bleiben auf das Bit gleich.
func _height_at(h: PackedFloat32Array, n: int, size: float, x: float, z: float) -> float:
	var u := clampf((x / size + 0.5) * (n - 1), 0.0, n - 1.001); var v := clampf((z / size + 0.5) * (n - 1), 0.0, n - 1.001)
	var i := int(u); var j := int(v); var a := u - i; var b := v - j
	return lerpf(lerpf(h[j * n + i], h[j * n + i + 1], a), lerpf(h[(j + 1) * n + i], h[(j + 1) * n + i + 1], a), b)

## Alle gebackenen Pflanzen und Felsen: am Bach entfernen, sonst um die Aenderung des Gelaendes verschieben.
func _bake_brook() -> void:
	var cfg: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(ProjectSettings.globalize_path("res://").path_join("../data/tuning.json")))["brook"]
	var line: Array = JSON.parse_string(FileAccess.get_file_as_string(MAP + "brook.json"))["line"]
	var n: int = meta["core_n"]; var size: float = meta["core_size"]
	var before: PackedFloat32Array = (load(MAP + "terrain_core_collision.res") as HeightMapShape3D).map_data
	var after := _heights("heights_core.bin", n)
	for file: String in ["forest_FirA", "forest_FirB", "forest_FirC", "bushes", "grass", "rocks_RockA", "rocks_RockB"]:
		var path := MAP + file + ".res"
		var mm: MultiMesh = load(path)
		var buf := mm.buffer; var w := buf.size() / mm.instance_count; var clear: float = cfg["tree_clear_m"] if file.begins_with("forest") else 0.8
		var kept := PackedFloat32Array(); var gone := 0; var moved := 0
		for i in mm.instance_count:
			var x := buf[i * w + 3]; var z := buf[i * w + 11]; var hit := false
			for p in line:
				var r: float = p[3] + clear
				if absf(p[0] - x) < r and absf(p[1] - z) < r and Vector2(p[0] - x, p[1] - z).length() < r: hit = true; break
			if hit: gone += 1; continue
			var dy := _height_at(after, n, size, x, z) - _height_at(before, n, size, x, z)
			var one := buf.slice(i * w, (i + 1) * w)
			if absf(dy) > 0.005: one[7] += dy; moved += 1
			kept.append_array(one)
		if gone == 0 and moved == 0: continue
		mm.instance_count = kept.size() / w
		mm.buffer = kept
		ResourceSaver.save(mm, path)
		print("  %s: %d weg, %d auf neue Hoehe" % [file, gone, moved])
	_bake_terrain_core()

	var verts := PackedVector3Array(); var nrm := PackedVector3Array(); var tan := PackedFloat32Array(); var uv := PackedVector2Array(); var uv2 := PackedVector2Array(); var idx := PackedInt32Array()
	var mid := PackedVector3Array(); var half := PackedFloat32Array(); var rush := PackedFloat32Array(); var cols := 7
	for i in line.size():
		var p: Array = line[i]; var a: Array = line[maxi(i - 2, 0)]; var b: Array = line[mini(i + 2, line.size() - 1)]
		var dir := Vector3(b[0] - a[0], b[2] - a[2], b[1] - a[1]).normalized(); var side := Vector3(-dir.z, 0, dir.x).normalized(); var up := side.cross(dir).normalized()
		if up.y < 0: up = -up
		mid.append(Vector3(p[0], p[2], p[1])); half.append(p[3]); rush.append(p[4])
		for k in cols:
			var q := -1.0 + 2.0 * k / (cols - 1); var reach: float = p[3] + 0.45
			verts.append(Vector3(p[0], p[2], p[1]) + side * q * reach); nrm.append(up); tan.append_array([dir.x, dir.y, dir.z, 1.0])
			uv.append(Vector2(i * cfg["step_m"], q * reach / p[3])); uv2.append(Vector2(p[3], p[4]))
	for i in line.size() - 1:
		for k in cols - 1:
			var a := i * cols + k; idx.append_array([a, a + cols, a + 1, a + 1, a + cols, a + cols + 1])
	# Vorderseite nach oben
	if (verts[idx[1]] - verts[idx[0]]).cross(verts[idx[2]] - verts[idx[0]]).y > 0.0:
		for k in range(0, idx.size(), 3): var c := idx[k + 1]; idx[k + 1] = idx[k + 2]; idx[k + 2] = c
	var arr := []; arr.resize(Mesh.ARRAY_MAX)
	arr[Mesh.ARRAY_VERTEX] = verts; arr[Mesh.ARRAY_NORMAL] = nrm; arr[Mesh.ARRAY_TANGENT] = tan; arr[Mesh.ARRAY_TEX_UV] = uv; arr[Mesh.ARRAY_TEX_UV2] = uv2; arr[Mesh.ARRAY_INDEX] = idx
	var m := ArrayMesh.new(); m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
	m.set_meta("line", mid); m.set_meta("half", half); m.set_meta("rush", rush)
	ResourceSaver.save(m, MAP + "brook.res")

func _clear_core_meadow() -> void:
	var land: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(ProjectSettings.globalize_path("res://").path_join("../data/tuning.json")))["far_land"]
	var m: Array = land["core_meadow"]
	var edge := FastNoiseLite.new(); edge.seed = 8; edge.frequency = 1.0 / 26.0; edge.noise_type = FastNoiseLite.TYPE_SIMPLEX_SMOOTH
	for k in meta["trees"].keys():
		var path := MAP + "forest_%s.res" % k
		var mm: MultiMesh = load(path)
		var buf := mm.buffer; var w := buf.size() / mm.instance_count
		var kept := PackedFloat32Array(); var gone := 0
		for i in mm.instance_count:
			var x := buf[i * w + 3]; var z := buf[i * w + 11]
			var d := Vector2((x - m[0]) / m[2], (z - m[1]) / m[3]).length() + edge.get_noise_2d(x, z) * 0.18
			# Fester Zufall je Stelle: einzelne Tannen bleiben stehen
			if d < 1.0 and (hash(Vector2i(roundi(x * 10.0), roundi(z * 10.0))) % 1000) / 1000.0 > land["core_meadow_trees"]:
				gone += 1; continue
			kept.append_array(buf.slice(i * w, (i + 1) * w))
		if gone == 0: continue
		mm.instance_count = kept.size() / w
		mm.buffer = kept
		ResourceSaver.save(mm, path)
		print("  %s: %d Tannen weg, %d bleiben" % [k, gone, mm.instance_count])

# ------------------------------------------------------------------ Umgebung + Materialien (als Ressourcen -> im Editor anpassbar)
func _save_env() -> void:
	# Stand evening.tres vom 21.12.2026: Himmel-Shader mit Wolken/Sternen, Tiefen-Nebel (fog_mode Depth).
	var sky_mat := ShaderMaterial.new(); sky_mat.shader = load("res://assets/shaders/sky_stylized.gdshader")
	sky_mat.set_shader_parameter("top_color", Color(0.5, 0.58, 0.8))
	sky_mat.set_shader_parameter("horizon_color", Color(1.0, 0.76, 0.56))
	sky_mat.set_shader_parameter("cloud_color", Color(1.0, 0.82, 0.68))
	sky_mat.set_shader_parameter("noise_tex", load(ENV_DIR + "noise_tile.tres"))
	sky_mat.set_shader_parameter("cloud_cover", 0.42)
	sky_mat.set_shader_parameter("cloud_scale", 0.12)
	sky_mat.set_shader_parameter("cloud_offset", Vector2(0.0, 0.0))
	sky_mat.set_shader_parameter("stars", 0.0)
	var sky := Sky.new(); sky.sky_material = sky_mat
	var env := Environment.new()
	env.background_mode = Environment.BG_SKY; env.sky = sky
	env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY; env.ambient_light_energy = 0.7
	env.tonemap_mode = Environment.TONE_MAPPER_AGX; env.tonemap_exposure = 1.05
	env.ssao_enabled = true; env.ssao_radius = 1.2; env.ssao_intensity = 1.4
	env.glow_enabled = true; env.glow_intensity = 0.5; env.glow_bloom = 0.04
	env.fog_enabled = true; env.fog_mode = Environment.FOG_MODE_DEPTH
	env.fog_light_color = Color(0.90, 0.72, 0.60); env.fog_sun_scatter = 0.45
	env.fog_density = 0.78; env.fog_aerial_perspective = 0.4; env.fog_sky_affect = 0.15
	env.fog_depth_curve = 0.8; env.fog_depth_begin = 30.0; env.fog_depth_end = 3400.0
	env.adjustment_enabled = true; env.adjustment_saturation = 1.05
	ResourceSaver.save(env, env_dir + "evening.tres")

func _save_materials(noise: Texture2D) -> void:
	# Farben = Stand mat_*.tres vom 21.12.2026 (weichen von den Shader-Vorgaben ab). Die dort noch stehenden
	# Parameter c_needles und c_moss kennt terrain.gdshader nicht mehr; sie werden nicht mehr geschrieben.
	var t := ShaderMaterial.new(); t.shader = load("res://assets/shaders/terrain.gdshader")
	t.set_shader_parameter("splat", load(MAP + "splat_core.png"))   # terrain.gdshader v3 braucht kein Rauschen mehr
	t.set_shader_parameter("c_grass", Color(0.45, 0.62, 0.29)); t.set_shader_parameter("c_grass_dry", Color(0.66, 0.65, 0.34))
	t.set_shader_parameter("c_needles", Color(0.46, 0.39, 0.25)); t.set_shader_parameter("c_moss", Color(0.37, 0.52, 0.26))
	t.set_shader_parameter("c_forest_floor", Color(0.35, 0.45, 0.25)); t.set_shader_parameter("c_forest_bare", Color(0.41, 0.38, 0.25))
	t.set_shader_parameter("floor_bare", 0.3); t.set_shader_parameter("floor_moss", 1.0); t.set_shader_parameter("floor_needles", 0.4)
	t.set_shader_parameter("c_dirt", Color(0.52, 0.39, 0.27)); t.set_shader_parameter("c_rock", Color(0.55, 0.54, 0.5))
	ResourceSaver.save(t, env_dir + "mat_terrain.tres")
	var r := ShaderMaterial.new(); r.shader = load("res://assets/shaders/road.gdshader"); r.set_shader_parameter("noise_tex", noise)
	ResourceSaver.save(r, env_dir + "mat_road.tres")
	var f := ShaderMaterial.new(); f.shader = load("res://assets/shaders/terrain_far.gdshader")
	f.set_shader_parameter("c_canopy", Color(0.13, 0.27, 0.17)); f.set_shader_parameter("c_canopy2", Color(0.2, 0.36, 0.2))
	f.set_shader_parameter("c_rock", Color(0.52, 0.48, 0.45)); f.set_shader_parameter("rock_from", 230.0)
	ResourceSaver.save(f, env_dir + "mat_terrain_far.tres")
	var c := StandardMaterial3D.new(); c.albedo_color = Color(0.12, 0.11, 0.10); c.roughness = 0.6
	ResourceSaver.save(c, env_dir + "mat_cable.tres")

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

func _build_world_scene() -> bool:
	# Erst pruefen, dann bauen: fehlt ein Welt-Skript (C# nicht gebaut), wird nichts geschrieben.
	var scripts := {}
	for sn in WORLD_SCRIPTS.keys():
		var sc: Script = load(WORLD_SCRIPTS[sn])
		if sc == null or not sc.can_instantiate():
			push_error("bake_world: %s ist nicht ladbar (C#-Projekt gebaut? dotnet build godot/SmokeSpotters.csproj). Szene NICHT geschrieben." % WORLD_SCRIPTS[sn])
			return false
		scripts[sn] = sc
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
	for rk in ["RockA", "RockB"]:
		var rm := MultiMeshInstance3D.new(); rm.multimesh = load(MAP + "rocks_%s.res" % rk); _add(veg, rm, "Rocks_" + rk)
	var gr := MultiMeshInstance3D.new(); gr.multimesh = load(MAP + "grass.res"); gr.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; gr.visibility_range_end = 120.0; _add(veg, gr, "GrassTufts")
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
	var sm := smoke.instantiate(); sm.position = DEMO_SMOKE_POS; _add(fx, sm, "DemoSmoke")
	var smoke2: PackedScene = load("res://scenes/fx/Smoke_Stage2_Fire.tscn")
	var sm2 := smoke2.instantiate(); sm2.position = DEMO_SMOKE2_POS; _add(fx, sm2, "DemoSmoke2")
	var cams := _add(root, Node3D.new(), "Cameras")
	for cn in meta["cameras"].keys():
		var cd: Dictionary = meta["cameras"][cn]
		var cam := Camera3D.new(); cam.fov = cd["fov"]; cam.far = 4000.0
		_add(cams, cam, cn)
		if CAM_OVERRIDES.has(cn):
			cam.position = CAM_OVERRIDES[cn]["pos"]; cam.rotation_degrees = CAM_OVERRIDES[cn]["rot_deg"]
		else:
			# Der Knoten haengt nicht im Szenenbaum, die Eltern stehen im Ursprung: lokales Transform = Welt-Transform.
			cam.transform = Transform3D(Basis.IDENTITY, _v3(cd["pos"])).looking_at(_v3(cd["look"]), Vector3.UP)
	(cams.get_node("Cam_Game_Road") as Camera3D).current = true
	var pois := _add(root, Node3D.new(), "POIs")
	for pn in meta["pois"].keys():
		var mk := Marker3D.new(); _add(pois, mk, pn); mk.position = _v3(meta["pois"][pn])
	# Ferne Bergketten und Streuung (Fernwald, Farne, Blumen ...): reine Skript-Knoten, bauen sich beim Start selbst auf.
	var backdrop := MeshInstance3D.new(); backdrop.set_script(scripts["Backdrop"]); _add(root, backdrop, "Backdrop")
	var scatter := Node3D.new(); scatter.set_script(scripts["Scatter"]); _add(root, scatter, "Scatter")
	for c in root.get_children(): _own(c, root)
	var ps := PackedScene.new()
	var err := ps.pack(root)
	if err == OK:
		err = ResourceSaver.save(ps, scene_dir + "KettleRidge.tscn")
	root.free()
	if err != OK:
		push_error("bake_world: KettleRidge.tscn nicht geschrieben (Fehler %d)." % err)
	return err == OK
