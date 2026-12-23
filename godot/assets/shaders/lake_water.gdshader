// Grosser See in der Ferne (FarLand.cs). Deckend: der Himmel spiegelt sich ueber das Glanzlicht der Umgebung, stimmt also zu
// jeder Tageszeit. Der Waldsaum am Gegenufer steht als dunkles, leicht zerfliessendes Spiegelbild im Wasser; Windfelder rauen
// die Flaeche streifenweise auf. Werte: tuning.json -> far_land.lake.
shader_type spatial;
render_mode cull_back, specular_schlick_ggx;

uniform vec3 color_deep : source_color = vec3(0.035, 0.10, 0.12);
uniform vec3 color_tree : source_color = vec3(0.07, 0.13, 0.08);
uniform vec2 lake_center;
uniform vec2 lake_half = vec2(280.0, 400.0);
uniform float treeline_m = 15.0;
uniform float wave_m = 7.0;
uniform float wave_strength = 0.05;
uniform float gust_m = 95.0;
uniform float roughness_calm = 0.05;
uniform float roughness_gust = 0.2;
uniform float speed = 0.35;
uniform vec3 lamp_at;                   // Fenster des Haeuschens (Welt)
uniform vec3 lamp_color : source_color = vec3(1.0, 0.62, 0.28);
uniform float lamp_energy = 0.0;

#include "res://assets/shaders/ground_noise.gdshaderinc"

varying vec3 wpos;

void vertex() {
	wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	vec2 p = wpos.xz;
	float t = TIME * speed;
	float dist = length(VERTEX);
	float gust = smoothstep(0.42, 0.72, gc_vnoise(p / gust_m + vec2(t * 0.06, t * 0.02)) * 0.7 + gc_vnoise(p / (gust_m * 0.31) - vec2(t * 0.1, 0.0)) * 0.3);

	// Wellen: Gefaelle eines wandernden Rauschens, in der Ferne feiner als ein Bildpunkt und darum schwaecher
	vec2 q = p / wave_m;
	float e = 0.2;
	float h = gc_vnoise(q + vec2(t, t * 0.4)) + gc_vnoise(q * 2.1 - vec2(t * 0.6, t)) * 0.5;
	float hx = gc_vnoise(q + vec2(t + e, t * 0.4)) + gc_vnoise((q + vec2(e, 0.0)) * 2.1 - vec2(t * 0.6, t)) * 0.5;
	float hz = gc_vnoise(q + vec2(t, t * 0.4 + e)) + gc_vnoise((q + vec2(0.0, e)) * 2.1 - vec2(t * 0.6, t)) * 0.5;
	vec2 g = vec2(hx - h, hz - h) / e * wave_strength * mix(0.45, 1.0, gust) * clamp(260.0 / dist, 0.25, 1.0);
	vec3 n = normalize(vec3(-g.x, 1.0, -g.y));

	// Spiegelbild des Waldsaums: Strahl bis zum Gegenufer (Ellipse), dahinter stehen Baeume bis treeline_m
	vec3 to_eye = normalize(CAMERA_POSITION_WORLD - wpos);
	vec3 r = reflect(-to_eye, n);
	vec2 dir = normalize(r.xz) / lake_half;
	vec2 o = (p - lake_center) / lake_half;
	float a = dot(dir, dir);
	float b = dot(o, dir);
	float far_shore = max((-b + sqrt(max(b * b - a * (dot(o, o) - 1.0), 0.0))) / a, 6.0);
	float rise = far_shore * r.y / max(length(r.xz), 0.001);
	float top = treeline_m * mix(0.7, 1.25, gc_vnoise((p + normalize(r.xz) * far_shore) / 11.0));
	float tree = 1.0 - smoothstep(top * 0.4, top * 1.6, rise);

	// Lichtstreifen der Fenster: der gespiegelte Strahl kommt nahe an der Lampe vorbei, Wellen ziehen ihn in die Laenge
	vec2 to_lamp = lamp_at.xz - p;
	float range = length(to_lamp);
	vec2 way = normalize(r.xz);
	float side = abs(way.x * to_lamp.y - way.y * to_lamp.x) / (1.6 + range * 0.012);
	float high = (r.y / max(length(r.xz), 0.001) * range - (lamp_at.y - wpos.y)) / (2.5 + range * 0.05);
	float streak = step(0.0, dot(way, to_lamp)) * exp(-side * side - high * high) * smoothstep(260.0, 20.0, range);
	EMISSION = lamp_color * lamp_energy * streak * mix(0.5, 1.4, gc_vnoise(q * vec2(0.6, 2.4) + t));

	ALBEDO = mix(color_deep, color_tree, tree);
	NORMAL = normalize((VIEW_MATRIX * vec4(n, 0.0)).xyz);
	ROUGHNESS = mix(roughness_calm, roughness_gust, gust);
	SPECULAR = mix(0.5, 0.2, tree);
}
