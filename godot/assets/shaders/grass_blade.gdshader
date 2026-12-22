// Grashalme und Wiesenblumen des GrassField (MultiMesh-Kacheln um die Kamera).
// - Fuss in der Bodenfarbe der Stelle (gleiche Rechnung wie terrain.gdshader, ground_common.gdshaderinc), Spitze heller.
// - Wind wie vegetation_wind.gdshader (gleiche Werte aus tuning.wind), Auslenkung quadratisch ueber die Halmhoehe.
// - Ausduennen nach aussen ohne Aufpoppen: jede Instanz hat einen Rang 0..1; sinkt der Anteil «keep» mit der
//   Entfernung unter den Rang, schrumpft der Bueschel in den Boden. GrassField.cs rechnet «keep» gleich und
//   zeichnet nur die Instanzen bis zu diesem Rang.
// Mesh: COLOR.r = Hoehe am Halm 0..1, COLOR.g = Bluetenblatt, COLOR.b = Bluetenmitte, UV = seitlicher Versatz
// des Eckpunkts von der Halmmitte (Meter, Modell-XZ). INSTANCE_CUSTOM: r Wald 0/1, g Zufall, b Bluetenfarbe, a Rang.
shader_type spatial;
render_mode world_vertex_coords, cull_disabled, diffuse_burley;

#include "res://assets/shaders/ground_common.gdshaderinc"

uniform vec4 c_tip : source_color = vec4(0.62, 0.76, 0.36, 1.0);      // Spitzenfarbe Wiese
uniform vec4 c_tip_forest : source_color = vec4(0.36, 0.5, 0.26, 1.0); // Spitzenfarbe im Wald
uniform vec4 c_petal_a : source_color = vec4(0.96, 0.95, 0.9, 1.0);
uniform vec4 c_petal_b : source_color = vec4(0.97, 0.82, 0.3, 1.0);
uniform vec4 c_petal_center : source_color = vec4(0.93, 0.68, 0.18, 1.0);
uniform float tip_mix = 0.75;        // wie stark die Spitze zur Spitzenfarbe geht (0 = ganz Bodenfarbe)
uniform float tone_var = 0.12;       // Helligkeitsstreuung je Bueschel
uniform float backlight = 0.25;      // Durchscheinen im Gegenlicht
uniform float normal_bend = 0.35;    // 0 = Normalen senkrecht nach oben, groesser = folgt der Halmneigung
uniform float forest_min_scale = 0.45; // Halme auf kahlem Waldboden schrumpfen bis auf diesen Anteil

uniform float radius_m = 64.0;
uniform float thin_start_m = 16.0;
uniform float far_share = 0.14;
uniform float thin_curve = 0.6;
uniform float fade_m = 10.0;
uniform float rank_band = 0.06;
uniform float far_widen = 1.6;       // Halme werden nach aussen breiter (gleicht das Ausduennen aus)

uniform float sway_m = 0.09;
uniform vec2 wind_dir = vec2(1.0, 0.0);
uniform float speed = 1.0;
uniform float gust_len_m = 60.0;
uniform float gust_speed = 0.5;
uniform float flutter = 0.15;
// Naesse (global day_wet aus dem Wetter): Halme etwas dunkler und mit leichtem Glanz.
global uniform float day_wet;
global uniform float day_wind;       // Windstaerke des Wetters (1 = normal)
uniform float wet_dark = 0.84;
uniform float wet_rough = 0.6;
uniform float wet_specular = 0.25;

varying vec3 v_col;
varying vec3 v_nrm;

void vertex() {
	vec3 root = MODEL_MATRIX[3].xyz;
	float h = COLOR.r;
	float is_forest = INSTANCE_CUSTOM.r;
	float rnd = INSTANCE_CUSTOM.g;
	float rank = INSTANCE_CUSTOM.a;

	// Farbe: Fuss = Boden, Spitze heller und je Bueschel leicht verschieden.
	float green;
	vec3 meadow = gc_grass(root.xz);
	vec3 wood = gc_forest(root.xz, green);
	vec3 base = mix(meadow, wood, is_forest);
	vec3 tip = mix(base, mix(c_tip.rgb, c_tip_forest.rgb, is_forest), tip_mix) * (1.0 + (rnd - 0.5) * 2.0 * tone_var);
	vec3 col = mix(base, tip, h);
	col = mix(col, mix(c_petal_a.rgb, c_petal_b.rgb, step(0.5, INSTANCE_CUSTOM.b)), COLOR.g);
	col = mix(col, c_petal_center.rgb, COLOR.b);
	v_col = col;

	// Ausduennen und Rand: gleiche Formel wie GrassField.Keep.
	float dist = distance(CAMERA_POSITION_WORLD.xz, root.xz);
	float t = clamp((dist - thin_start_m) / max(radius_m - thin_start_m, 0.01), 0.0, 1.0);
	float keep = mix(1.0, far_share, pow(t, thin_curve));
	float s = clamp((keep * (1.0 + rank_band) - rank) / rank_band, 0.0, 1.0);
	s *= 1.0 - smoothstep(radius_m - fade_m, radius_m, dist);
	s *= mix(1.0, mix(forest_min_scale, 1.0, green), is_forest);

	vec3 rel = VERTEX - root;
	rel += (MODEL_MATRIX * vec4(UV.x, 0.0, UV.y, 0.0)).xyz * far_widen * t;
	rel *= s;

	// Wind
	float size = length(MODEL_MATRIX[1].xyz);
	float phase = root.x * 0.37 + root.z * 0.23;
	float gust = 0.6 + 0.4 * sin(dot(root.xz, wind_dir) * 6.2832 / gust_len_m - TIME * gust_speed);
	float sway = 0.35 + 0.65 * sin(TIME * speed + phase) + flutter * sin(TIME * speed * 3.7 + phase * 1.7 + rel.y * 9.0);
	vec2 side = vec2(-wind_dir.y, wind_dir.x);
	float crosswind = 0.3 * sin(TIME * speed * 0.63 + phase * 2.1);
	rel.xz += (wind_dir * sway + side * crosswind) * gust * sway_m * day_wind * size * s * h * h;

	VERTEX = root + rel;
	// Normale nach oben gebogen: beleuchtet wie der Boden, flimmert nicht.
	vec2 outward = rel.xz / max(length(rel.xz), 0.0001);
	v_nrm = normalize(vec3(outward.x * normal_bend * h, 1.0, outward.y * normal_bend * h));
	NORMAL = v_nrm;
}

void fragment() {
	ALBEDO = v_col * mix(1.0, wet_dark, day_wet);
	// Beide Seiten gleich beleuchten (die Rueckseite wuerde sonst mit gedrehter Normale dunkel).
	NORMAL = normalize((VIEW_MATRIX * vec4(v_nrm, 0.0)).xyz);
	BACKLIGHT = v_col * backlight;
	ROUGHNESS = mix(1.0, wet_rough, day_wet);
	SPECULAR = mix(0.05, wet_specular, day_wet);
}
