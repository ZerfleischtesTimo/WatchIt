// Fallendes Laub (LeafFall.cs, GPUParticles3D): kleines Blatt-Quad, das um zwei Achsen trudelt und seitlich pendelt.
// Farbe je Teilchen aus dem Farbverlauf des Partikelmaterials (COLOR). Kein Alpha: Ein- und Ausblenden ueber die Groesse.
// INSTANCE_CUSTOM.y = Lebensphase 0..1 (ParticleProcessMaterial).
shader_type spatial;
render_mode cull_disabled, diffuse_burley;

uniform float spin = 1.6;        // Trudeln in rad/s
uniform float swing_m = 0.18;    // seitliches Pendeln in Metern
uniform float swing_speed = 1.3;
uniform float backlight = 0.35;

varying vec3 v_col;

void vertex() {
	float r = fract(sin(float(INSTANCE_ID) * 12.9898) * 43758.5453);
	float r2 = fract(r * 7.31 + 0.137);
	float phase = INSTANCE_CUSTOM.y;
	float size = smoothstep(0.0, 0.06, phase) * (1.0 - smoothstep(0.92, 1.0, phase));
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
}

void fragment() {
	ALBEDO = v_col;
	// Feste Normale nach oben: ruhiges Licht trotz Trudeln, beide Seiten gleich hell.
	NORMAL = normalize((VIEW_MATRIX * vec4(0.0, 1.0, 0.0, 0.0)).xyz);
	BACKLIGHT = v_col * backlight;
	ROUGHNESS = 1.0;
	SPECULAR = 0.0;
}
