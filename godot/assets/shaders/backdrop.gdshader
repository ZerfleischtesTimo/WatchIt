// Ferne Bergketten mit echtem Relief (Backdrop.cs): Sonnen- und Schattenflanken, Felsrinnen, Schnee an den Graten, Wald am Fuss.
// Kein Engine-Licht, kein Engine-Dunst: Die Grundfarbe ist die Kettenfarbe der Tageszeit (DayLight), dazu Horizontfarbe als
// Luftperspektive, hinten heller, am Fuss im Talnebel.
shader_type spatial;
render_mode unshaded, fog_disabled, cull_disabled, shadows_disabled;

global uniform vec3 day_sun_dir;

uniform vec3 ridge_color : source_color = vec3(0.5, 0.42, 0.5);
uniform vec3 horizon_color : source_color = vec3(0.98, 0.76, 0.58);
uniform float foot_haze = 0.3;
uniform float relief = 1.0;       // Staerke von Sonnen- und Schattenflanken
uniform float tree_line = 0.42;   // Anteil der Kettenhoehe, bis zu dem Wald steht
uniform float snow_line = 0.72;   // ab hier Schnee, wo es nicht zu steil ist

varying vec3 v_normal;
varying vec3 v_pos;

float hash(vec2 p) {
	p = fract(p * vec2(0.1031, 0.1030));
	p += dot(p, p.yx + 33.33);
	return fract((p.x + p.y) * p.x);
}

float noise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = p - i;
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), f.x), mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), f.x), f.y);
}

float fbm(vec2 p) {
	return noise(p) * 0.55 + noise(p * 2.13 + 7.7) * 0.29 + noise(p * 4.41 + 3.1) * 0.16;
}

void vertex() {
	v_normal = NORMAL;
	v_pos = VERTEX;
}

void fragment() {
	// COLOR.r = Dunstanteil der Kette, COLOR.g = Hoehe 0..1 gemessen an der hoechsten Spitze der Kette, UV.x = Bogenlaenge in Metern, UV.y = 0 Fuss, 1 Grat
	float height = COLOR.g;
	vec3 n = normalize(v_normal);
	// Rinnen und Felsbaender: in Falllinie gestreckt, ergeben die feine Zeichnung zwischen den Graten
	float gully = fbm(vec2(UV.x / 38.0, v_pos.y / 150.0));
	float band = fbm(vec2(UV.x / 210.0 + 5.0, v_pos.y / 26.0));
	float slope = 1.0 - n.y;
	float sun = clamp(dot(n, normalize(day_sun_dir)) + (gully - 0.5) * 0.75, 0.0, 1.0);
	float rock = smoothstep(tree_line - 0.10, tree_line + 0.10, height + (gully - 0.5) * 0.22 - slope * 0.05);
	float snow = smoothstep(snow_line - 0.06, snow_line + 0.08, height + (gully - 0.5) * 0.30 + (band - 0.5) * 0.10) * (1.0 - smoothstep(0.62, 0.86, slope + (band - 0.5) * 0.35));
	// Wald: dunkler, gruener, mit Koernung aus Baumspitzen
	float crowns = noise(vec2(UV.x / 7.0, v_pos.y / 9.0));
	vec3 forest = ridge_color * vec3(0.66, 0.80, 0.72) * (0.86 + 0.30 * crowns);
	vec3 stone = ridge_color * (0.88 + 0.30 * band);
	vec3 col = mix(forest, stone, rock);
	vec3 white = mix(ridge_color, horizon_color, 0.55) * 1.22 + 0.05;
	col = mix(col, white, snow * 0.85);
	// Licht: kuehle, dunklere Schattenflanke, warme Sonnenflanke
	vec3 shade = col * vec3(0.70, 0.76, 0.90);
	vec3 lit = col * 1.22 + horizon_color * 0.10;
	col = mix(col, mix(shade, lit, sun), relief);
	float haze = clamp(COLOR.r + (1.0 - UV.y) * (1.0 - UV.y) * foot_haze, 0.0, 1.0);
	ALBEDO = mix(col, horizon_color, haze);
}
