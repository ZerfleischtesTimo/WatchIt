shader_type spatial;
// Nasser Ueberzug fuer Gebautes im Regen (World/WetSheen.cs): liegt als zweiter Durchgang ueber dem Modell, dunkelt ab und glaenzt.
// Nach oben zeigende Flaechen werden ganz nass, senkrechte nach side; nach unten zeigende bleiben trocken. Naesse = global day_wet.
render_mode blend_mix, depth_draw_never, cull_back, shadows_disabled;

global uniform float day_wet;
uniform float side = 0.6;        // Anteil auf senkrechten Flaechen (0 = nur obenauf)
uniform float outward = 0.0;     // 1 = nur, was zur Vorderseite des Teils schaut (Waende: innen trocken)
uniform float dark = 0.42;       // Deckkraft der Abdunkelung
uniform float rough = 0.22;
uniform float drip_m = 0.16;     // Breite der Rinnsale an senkrechten Flaechen
uniform float drip_speed = 0.35;

varying vec3 v_pos;
varying vec3 v_normal;
varying float v_front;

float hash(vec2 p) {
	p = fract(p * vec2(123.34, 456.21));
	p += dot(p, p + 45.32);
	return fract(p.x * p.y);
}

float noise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), f.x), mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), f.x), f.y);
}

void vertex() {
	v_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	v_normal = normalize(mat3(MODEL_MATRIX) * NORMAL);
	v_front = dot(v_normal, normalize(MODEL_MATRIX[2].xyz));
}

void fragment() {
	vec3 n = normalize(v_normal);
	float up = smoothstep(0.12, 0.45, n.y);
	float upright = (1.0 - up) * smoothstep(-0.35, -0.05, n.y);
	// Rinnsale: schmale, langsam laufende Bahnen; obenauf Flecken
	float along = abs(n.x) > abs(n.z) ? v_pos.z : v_pos.x;
	float run = noise(vec2(along / drip_m, v_pos.y * 0.7 + TIME * drip_speed));
	float spots = noise(v_pos.xz * 2.3) * 0.6 + noise(v_pos.xz * 9.0) * 0.4;
	float wet = up * mix(0.8, 1.0, spots) + upright * side * mix(0.55, 1.0, run);
	wet *= mix(1.0, smoothstep(0.15, 0.5, v_front), outward);
	// Flach gesehen spiegelt der Wasserfilm den grauen Himmel; vom Umgebungslicht beleuchtet, also nachts von selbst dunkel
	float graze = pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), 3.0) * mix(0.35, 1.0, up) * mix(0.6, 1.0, spots);
	ALBEDO = mix(vec3(0.012, 0.016, 0.022), vec3(0.50, 0.56, 0.62), graze);
	ROUGHNESS = mix(rough + 0.18, rough, mix(run, spots, up));
	SPECULAR = 0.7;
	ALPHA = clamp(day_wet * wet * mix(dark, 0.6, graze), 0.0, 1.0);
}
