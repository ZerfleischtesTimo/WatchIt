// Fallendes Laub (LeafFall.cs, GPUParticles3D): kleines Blatt-Quad, das um zwei Achsen trudelt und seitlich pendelt.
// Farbe je Teilchen aus dem Farbverlauf des Partikelmaterials (COLOR). Kein Alpha: Ein- und Ausblenden ueber die Groesse.
// INSTANCE_CUSTOM.y = Lebensphase 0..1 (ParticleProcessMaterial).
shader_type spatial;
render_mode cull_disabled, diffuse_burley;

uniform float spin = 1.6;        // Trudeln in rad/s
uniform float swing_m = 0.18;    // seitliches Pendeln in Metern
uniform float swing_speed = 1.3;
uniform float backlight = 0.35;
uniform float near_fade_m = 1.4;  // direkt vor der Kamera verschwinden, sonst fliegen handgrosse Flaechen durchs Bild

varying vec3 v_col;
varying vec2 v_leaf;             // x = Abstand von der Mittelrippe 0..1, y = entlang des Blatts 0..1

void vertex() {
	float r = fract(sin(float(INSTANCE_ID) * 12.9898) * 43758.5453);
	float r2 = fract(r * 7.31 + 0.137);
	float phase = INSTANCE_CUSTOM.y;
	float size = smoothstep(0.0, 0.06, phase) * (1.0 - smoothstep(0.92, 1.0, phase));
	size *= smoothstep(near_fade_m * 0.45, near_fade_m, distance(MODEL_MATRIX[3].xyz, CAMERA_POSITION_WORLD));
	float a = TIME * spin * (0.5 + r) + r * 6.2832;
	float b = TIME * spin * (0.3 + r2 * 0.6) + r2 * 6.2832;
	vec3 p = VERTEX * size;
	// um X kippen, dann um Y drehen
	p = vec3(p.x, p.y * cos(a) - p.z * sin(a), p.y * sin(a) + p.z * cos(a));
	p = vec3(p.x * cos(b) + p.z * sin(b), p.y, -p.x * sin(b) + p.z * cos(b));
	p.x += sin(TIME * swing_speed * (0.7 + r2 * 0.6) + r * 40.0) * swing_m * size;
	p.z += cos(TIME * swing_speed * (0.6 + r * 0.5) + r2 * 40.0) * swing_m * 0.6 * size;
	VERTEX = p;
	v_col = COLOR.rgb;
	v_leaf = UV;
}

void fragment() {
	// Mittelrippe hell, feine Seitenadern, Rand etwas dunkler
	float rib = 1.0 - smoothstep(0.04, 0.12, abs(v_leaf.x));
	float vein = smoothstep(0.75, 1.0, sin((v_leaf.y * 9.0 - abs(v_leaf.x) * 2.2) * 6.2832) * 0.5 + 0.5);
	vec3 col = v_col * (1.0 - 0.28 * abs(v_leaf.x)) * (1.0 + 0.28 * rib - 0.12 * vein);
	ALBEDO = col;
	// Feste Normale nach oben: ruhiges Licht trotz Trudeln, beide Seiten gleich hell.
	NORMAL = normalize((VIEW_MATRIX * vec4(0.0, 1.0, 0.0, 0.0)).xyz);
	BACKLIGHT = col * backlight;
	ROUGHNESS = 1.0;
	SPECULAR = 0.0;
}
