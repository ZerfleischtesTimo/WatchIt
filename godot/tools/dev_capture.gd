extends Node
## Dev-Werkzeug (nur Editor/CI): Rendert eine Szene und speichert einen Screenshot.
## Aufruf (immer ueber tools/test/capture.sh, nie direkt mit Fenster):
##   godot --path godot -- --capture=res://scenes/world/KettleRidge.tscn --out=/tmp/shot.png
##     [--cam=Name | --cams=A,B]   Kamera(s) aus der Szene; {cam} im Ausgabepfad wird ersetzt
##     [--frames=60]               Bilder abwarten, bevor gespeichert wird (je Kamera)
##     [--size=1600x900]           Bildgroesse
##     [--portrait]                Hochformat fuer Shorts: 1080x1920, falls --size nicht schon hochkant ist
##     [--shots=<datei>]           Mehrere Bilder in einem Start: je Zeile "name: befehl; befehl; ..." (Konsolenbefehle wie
##                                 tp x y z gier neigung, time 18, weather rain, repair stage 4). --out ist dann ein Ordner.
##     [--hide-hud]                CanvasLayer 'Hud' der Spielszene ausblenden (Uhr, Fadenkreuz, Debug-Zeile)
## Mit --solo, --host oder --join (auch ohne '=') wechselt NetSession selbst in die Spielszene; dann wird nur gewartet.
## Ohne --capture tut das Autoload nichts. Bewusst GDScript, weil es auch mit der Standard-Edition laufen muss.

const PORTRAIT_SIZE := Vector2i(1080, 1920)

func _ready() -> void:
	# Gleiche Regeln wie CmdArgs.cs: '--name=wert' und blanke Schalter '--name' (Wert "").
	var args := {}
	for a in OS.get_cmdline_user_args():
		if not a.begins_with("--"):
			continue
		var body := a.substr(2)
		var eq := body.find("=")
		if eq < 0:
			args[body] = ""
		else:
			args[body.substr(0, eq)] = body.substr(eq + 1)
	if not args.has("capture"):
		return
	var want := _wanted_size(args)
	var win := get_window()
	var screen := DisplayServer.screen_get_size()
	if want.x > screen.x or want.y > screen.y:
		# Groesser als der Bildschirm (Hochformat 1080x1920 auf einem 1080p-Schirm): ohne Rahmen laesst Windows mehr zu.
		win.borderless = true
		win.position = Vector2i.ZERO
	win.size = want
	var cur := get_tree().current_scene
	if args.has("solo") or args.has("host") or args.has("join"):
		# NetSession wechselt selbst in die Spielszene (AutoStartFromArgs): nicht parallel wechseln, nur warten.
		while get_tree().current_scene == null or get_tree().current_scene.scene_file_path != args["capture"]:
			await get_tree().process_frame
	elif cur == null or cur.scene_file_path != args["capture"]:
		get_tree().change_scene_to_file.call_deferred(args["capture"])
		while get_tree().current_scene == null or get_tree().current_scene.scene_file_path != args["capture"]:
			await get_tree().process_frame
	await get_tree().process_frame
	if args.has("hide-hud"):
		var hud := get_tree().current_scene.find_child("Hud", true, false)
		if hud is CanvasLayer:
			(hud as CanvasLayer).visible = false
		else:
			print("CAPTURE WARN kein CanvasLayer 'Hud' in ", args["capture"])
	if args.has("shots"):
		await _shots(args, want)
		get_tree().quit()
		return
	var cams: Array = str(args.get("cams", args.get("cam", ""))).split(",", false)
	if cams.is_empty():
		cams = [""]
	for cn in cams:
		if cn != "":
			var cam := get_tree().current_scene.find_child(cn, true, false)
			if cam is Camera3D:
				(cam as Camera3D).make_current()
			else:
				print("CAPTURE WARN Kamera nicht gefunden: ", cn)
		# Bekommt das Fenster die Groesse nicht (Hochformat auf einem 1080p-Schirm), rendert ein eigener
		# SubViewport dieselbe Welt in voller Aufloesung. Dort fehlt alles in 2D (HUD, Menue).
		var off: SubViewport = null
		var off_cam: Camera3D = null
		# Das Fenster bekommt seine Groesse erst nach ein paar Frames.
		for i in 6:
			await get_tree().process_frame
		var have := Vector2i(get_viewport().get_texture().get_image().get_size())   # das Bild zaehlt, nicht die Textur-Angabe
		if have != want and get_viewport().get_camera_3d() != null:
			off = SubViewport.new()
			off.size = want
			off.world_3d = get_viewport().world_3d
			off.msaa_3d = get_viewport().msaa_3d
			off.screen_space_aa = get_viewport().screen_space_aa
			off.render_target_update_mode = SubViewport.UPDATE_ALWAYS
			off_cam = Camera3D.new()
			off.add_child(off_cam)
			get_tree().root.add_child(off)
			off_cam.make_current()
			print("CAPTURE INFO Fenster ist ", have.x, "x", have.y, ", rendere ", want.x, "x", want.y, " in eigenem Viewport (ohne 2D)")
		# Messung: Renderzeit des Bild-Viewports (CPU und GPU) und Zeichenaufrufe, gemittelt ueber die letzten Bilder.
		var perf_vp: RID = (off if off != null else get_viewport()).get_viewport_rid()
		RenderingServer.viewport_set_measure_render_time(perf_vp, true)
		var perf_cpu := 0.0; var perf_gpu := 0.0; var perf_n := 0
		var total := int(args.get("frames", "4"))
		for i in total:
			if i >= total - 30 and i > 2:
				perf_cpu += RenderingServer.viewport_get_measured_render_time_cpu(perf_vp)
				perf_gpu += RenderingServer.viewport_get_measured_render_time_gpu(perf_vp)
				perf_n += 1
			if i == total - 1 and perf_n > 0:
				print("CAPTURE PERF cpu_ms=%.2f gpu_ms=%.2f draws=%d prims=%d" % [perf_cpu / perf_n, perf_gpu / perf_n,
					RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME),
					RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_PRIMITIVES_IN_FRAME)])
			if off_cam != null:
				var src := get_viewport().get_camera_3d()
				if src != null:
					off_cam.global_transform = src.global_transform
					off_cam.fov = src.fov
					off_cam.near = src.near
					off_cam.far = src.far
			await get_tree().process_frame
		var out := str(args.get("out", "/tmp/capture.png")).replace("{cam}", cn)
		var img: Image
		if off != null:
			await RenderingServer.frame_post_draw
			img = off.get_texture().get_image()
			off.queue_free()
		else:
			img = get_viewport().get_texture().get_image()
		img = _fit(img, want)
		img.save_png(out)
		print("CAPTURED ", out, " ", img.get_width(), "x", img.get_height())
	get_tree().quit()

## Mehrere Aufnahmen in einem Start: vor jedem Bild die Konsolenbefehle der Zeile ausfuehren, dann --frames Bilder warten.
func _shots(args: Dictionary, want: Vector2i) -> void:
	var f := FileAccess.open(str(args["shots"]), FileAccess.READ)
	if f == null:
		print("CAPTURE ERROR --shots nicht lesbar: ", args["shots"])
		return
	var console := get_node_or_null("/root/DevConsole")
	var vp := get_viewport().get_viewport_rid()
	RenderingServer.viewport_set_measure_render_time(vp, true)
	for i in 60:                     # Welt fertig aufbauen lassen (Gras, Streuung)
		await get_tree().process_frame
	for raw in f.get_as_text().split("\n"):
		var line := raw.strip_edges()
		if line == "" or line.begins_with("#"):
			continue
		var cut := line.find(":")
		var shot := line.substr(0, cut).strip_edges() if cut > 0 else line
		for cmd in (line.substr(cut + 1).split(";", false) if cut > 0 else PackedStringArray()):
			var answer := str(console.call("Execute", cmd.strip_edges())) if console != null else "keine Konsole"
			if answer.begins_with("Unbekannt") or answer.begins_with("Aufruf") or answer.begins_with("Fehler") or console == null:
				print("CAPTURE ERROR ", shot, ": ", cmd, " -> ", answer)
		var total := maxi(int(args.get("frames", "60")), 30)
		var cpu := 0.0; var gpu := 0.0
		for i in total:
			if i >= total - 20:
				cpu += RenderingServer.viewport_get_measured_render_time_cpu(vp) / 20.0
				gpu += RenderingServer.viewport_get_measured_render_time_gpu(vp) / 20.0
			await get_tree().process_frame
		await RenderingServer.frame_post_draw
		var img := _fit(get_viewport().get_texture().get_image(), want)
		var path := str(args["out"]).path_join(shot + ".png")
		img.save_png(path)
		print("CAPTURED %s cpu_ms=%.2f gpu_ms=%.2f draws=%d prims=%d" % [path, cpu, gpu,
			RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME),
			RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_PRIMITIVES_IN_FRAME)])

func _wanted_size(args: Dictionary) -> Vector2i:
	var want := Vector2i(1600, 900)
	var sz := str(args.get("size", "")).to_lower().split("x")
	if sz.size() == 2 and int(sz[0]) > 0 and int(sz[1]) > 0:
		want = Vector2i(int(sz[0]), int(sz[1]))
	elif args.has("size"):
		print("CAPTURE WARN --size unlesbar ('", args["size"], "'), nehme ", want.x, "x", want.y)
	if args.has("portrait") and want.x >= want.y:
		want = PORTRAIT_SIZE
	return want

## Liefert das Bild in der gewuenschten Groesse. Hat das Fenster die Groesse nicht bekommen (Windows begrenzt Fenster
## auf die Bildschirmgroesse), wird mittig auf das Seitenverhaeltnis beschnitten und skaliert. Der Bildausschnitt stimmt
## dann trotzdem (das Sichtfeld ist vertikal definiert), das Bild ist aber hochgerechnet: Warnung im Log.
func _fit(img: Image, want: Vector2i) -> Image:
	var got := Vector2i(img.get_width(), img.get_height())
	if got == want:
		return img
	print("CAPTURE WARN Fenster ist ", got.x, "x", got.y, " statt ", want.x, "x", want.y, ": beschnitten und skaliert")
	var aspect := float(want.x) / float(want.y)
	var cw := got.x
	var ch := got.y
	if float(got.x) / float(got.y) > aspect:
		cw = maxi(1, int(round(got.y * aspect)))
	else:
		ch = maxi(1, int(round(got.x / aspect)))
	var crop := img.get_region(Rect2i((got.x - cw) / 2, (got.y - ch) / 2, cw, ch))
	crop.resize(want.x, want.y, Image.INTERPOLATE_LANCZOS)
	return crop
