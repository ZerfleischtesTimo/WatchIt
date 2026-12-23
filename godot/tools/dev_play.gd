extends Node
## Dev-Werkzeug: spielt eine Eingabefolge ab (echte InputEvents wie von Tastatur und Maus) und speichert Bilder.
## Damit laesst sich ein Ablauf «von Hand» pruefen, ohne dass ein Fenster sichtbar ist (tools/test/play.sh).
## Aufruf: godot --path godot -- --solo --play=<datei> [--play-out=<ordner>]
## Zeilen der Datei (Leerzeilen und # werden uebersprungen):
##   wait 1.5            Sekunden warten
##   down W | up W       Taste halten / loslassen (Namen wie in OS.find_keycode_from_string: W, E, Tab, Space, F1, Escape)
##   tap E [0.1]         Taste kurz druecken
##   hold E 2.0          Taste so lange halten
##   look 200 -40        Maus relativ bewegen (Pixel, in kleinen Schritten ueber 0.3 s)
##   click left|right    Mausklick in Bildmitte (bzw. an der letzten Position von 'move')
##   mdown left | mup left
##   move 640 360        Mauszeiger setzen (fuer Menues)
##   wheel up|down
##   shot name           Bild <ordner>/<name>.png
##   log text            Zeile ins Log
##   quit

var _pos := Vector2(640, 360)

func _ready() -> void:
	var file := ""
	var out := "user://play"
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--play="):
			file = a.substr(7)
		elif a.begins_with("--play-out="):
			out = a.substr(11)
	if file == "":
		return
	var f := FileAccess.open(file, FileAccess.READ)
	if f == null:
		print("PLAY FEHLER Datei nicht lesbar: ", file)
		get_tree().quit(2)
		return
	var lines := f.get_as_text().split("\n")
	_pos = Vector2(get_window().size) * 0.5
	for raw in lines:
		var line := raw.strip_edges()
		if line == "" or line.begins_with("#"):
			continue
		var p := line.split(" ", false)
		# Zu kurze Zeile: melden und beenden. Ein Skriptfehler liesse das unsichtbare Spiel bis zum Timeout weiterlaufen.
		if p[0] in ["click", "mdown", "mup"] and p.size() < 2:
			p.append("left")
		if p.size() < {"wait": 2, "down": 2, "up": 2, "tap": 2, "hold": 3, "look": 3, "move": 3, "wheel": 2, "shot": 2}.get(p[0], 1):
			print("PLAY FEHLER Angabe fehlt: ", line)
			get_tree().quit(2)
			return
		match p[0]:
			"wait":
				await get_tree().create_timer(float(p[1])).timeout
			"down":
				_key(p[1], true)
			"up":
				_key(p[1], false)
			"tap":
				_key(p[1], true)
				await get_tree().create_timer(float(p[2]) if p.size() > 2 else 0.25).timeout
				_key(p[1], false)
			"hold":
				_key(p[1], true)
				await get_tree().create_timer(float(p[2])).timeout
				_key(p[1], false)
			"look":
				var total := Vector2(float(p[1]), float(p[2]))
				for i in 10:
					var m := InputEventMouseMotion.new()
					m.relative = total / 10.0
					m.screen_relative = m.relative
					m.position = _pos
					Input.parse_input_event(m)
					await get_tree().create_timer(0.03).timeout
			"move":
				_pos = Vector2(float(p[1]), float(p[2]))
				var mm := InputEventMouseMotion.new()
				mm.position = _pos
				mm.global_position = _pos
				Input.parse_input_event(mm)
				Input.warp_mouse(_pos)
			"click":
				_button(p[1], true)
				await get_tree().create_timer(0.25).timeout
				_button(p[1], false)
			"mdown":
				_button(p[1], true)
			"mup":
				_button(p[1], false)
			"wheel":
				var w := InputEventMouseButton.new()
				w.button_index = MOUSE_BUTTON_WHEEL_UP if p[1] == "up" else MOUSE_BUTTON_WHEEL_DOWN
				w.pressed = true
				w.position = _pos
				Input.parse_input_event(w)
			"shot":
				await RenderingServer.frame_post_draw
				var img := get_viewport().get_texture().get_image()
				var path := out.path_join(p[1] + ".png")
				var err := img.save_png(path)
				print("PLAY BILD ", path, " ", img.get_size(), " err=", err)
			"state":
				print("PLAY STATE interact=", Input.is_action_pressed("interact"), " use=", Input.is_action_pressed("use"), " mouse_mode=", Input.mouse_mode, " paused=", get_tree().paused)
			"log":
				print("PLAY ", line.substr(4))
			"quit":
				get_tree().quit()
				return
			_:
				print("PLAY FEHLER unbekannte Zeile: ", line)
		await get_tree().process_frame
	print("PLAY ENDE")
	get_tree().quit()

func _key(name: String, pressed: bool) -> void:
	var e := InputEventKey.new()
	var code := OS.find_keycode_from_string(name)
	e.keycode = code
	e.physical_keycode = code
	e.pressed = pressed
	Input.parse_input_event(e)

func _button(name: String, pressed: bool) -> void:
	var e := InputEventMouseButton.new()
	e.button_index = MOUSE_BUTTON_RIGHT if name == "right" else MOUSE_BUTTON_LEFT
	e.pressed = pressed
	e.position = _pos
	e.global_position = _pos
	Input.parse_input_event(e)
