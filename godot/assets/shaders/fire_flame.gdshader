shader_type spatial;
// Lagerfeuer-Flamme: kantige Zunge aus wenigen Flaechen statt Partikel-Wolke. Die Zunge wiegt sich und
// streckt sich im Takt, die Farbe laeuft in Stufen vom hellen Kern zur roten Spitze. Unbeleuchtet, damit
// sie nachts von selbst leuchtet (Glow im Environment). Werte setzt Camp.cs aus tuning.json → camp.
render_mode unshaded, cull_disabled, shadows_disabled;

uniform vec3 color_core : source_color = vec3(1.0, 0.86, 0.45);
uniform vec3 color_mid : source_color = vec3(1.0, 0.5, 0.12);
uniform vec3 color_tip : source_color = vec3(0.78, 0.16, 0.05);
uniform float energy = 1.6;
uniform float sway_m = 0.05;
uniform float speed = 3.0;
uniform float stretch = 0.18;
uniform float burn = 1.0;          // 0 = aus, 1 = brennt voll
instance uniform float phase = 0.0;

varying float v_h;

void vertex() {
	// UV.y = Hoehe 0 (Fuss) bis 1 (Spitze).
	float h = UV.y;
	float t = TIME * speed + phase;
	float grow = burn * (1.0 + stretch * sin(t * 1.9) * h);
	VERTEX.y *= grow;
	float lean = h * h;
	VERTEX.x += (sin(t * 1.3 + h * 3.5) + 0.5 * sin(t * 2.9 + phase)) * sway_m * lean;
	VERTEX.z += (cos(t * 1.7 + h * 2.8) + 0.5 * cos(t * 2.3 + phase * 1.7)) * sway_m * lean;
	// Zunge wird beim Strecken schlanker: Volumen bleibt ungefaehr gleich.
	VERTEX.xz *= mix(1.0, 1.0 / max(grow, 0.2), 0.35 * h) * mix(0.2, 1.0, burn);
	v_h = h;
}

void fragment() {
	// Drei Farbstufen mit schmalem Uebergang: liest sich flaechig wie die Modelle.
	vec3 c = mix(color_core, color_mid, smoothstep(0.3, 0.42, v_h));
	c = mix(c, color_tip, smoothstep(0.7, 0.86, v_h));
	// Leichte Facetten-Abstufung ueber die Flaechennormale (Ansichtsraum).
	float facet = 0.86 + 0.14 * abs(normalize(NORMAL).z);
	ALBEDO = c * facet * energy;
}
