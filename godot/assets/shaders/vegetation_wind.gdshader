shader_type spatial;
render_mode world_vertex_coords, cull_back;

// Pflanzen im Wind: Die Auslenkung waechst quadratisch mit der Hoehe ueber dem Fusspunkt (Stamm bleibt stehen, Wipfel wiegt).
// Boeen wandern als Welle in Windrichtung ueber den Wald, jede Pflanze schwingt mit eigener Phase. Farbe wie das
// Palettenmaterial, multipliziert mit der Instanzfarbe (VegetationTint).
uniform vec3 albedo : source_color = vec3(1.0);
uniform float roughness = 1.0;
uniform float sway_m = 0.2;      // Auslenkung an der Spitze in Metern
uniform float height_m = 10.0;   // Hoehe des Modells
uniform vec2 wind_dir = vec2(1.0, 0.0);
uniform float speed = 1.0;       // Schwingungen je Sekunde (rad/s)
uniform float gust_len_m = 60.0; // Wellenlaenge der Boeen
uniform float gust_speed = 0.5;
uniform float flutter = 0.15;    // Anteil schnelles Zittern
// Naesse (global day_wet aus dem Wetter): Laub und Nadeln etwas dunkler, glatter.
global uniform float day_wet;
global uniform float day_wind;   // Windstaerke des Wetters (1 = normal)
uniform float wet_dark = 0.85;
uniform float wet_rough = 0.6;   // Anteil der Rauheit bei ganz nass

void vertex() {
	vec3 root = MODEL_MATRIX[3].xyz;
	float h = clamp((VERTEX.y - root.y) / height_m, 0.0, 1.5);
	float phase = root.x * 0.37 + root.z * 0.23;
	float gust = 0.6 + 0.4 * sin(dot(root.xz, wind_dir) * 6.2832 / gust_len_m - TIME * gust_speed);
	float sway = 0.35 + 0.65 * sin(TIME * speed + phase) + flutter * sin(TIME * speed * 3.7 + phase * 1.7 + VERTEX.y * 0.9);
	vec2 side = vec2(-wind_dir.y, wind_dir.x);
	float cross = 0.3 * sin(TIME * speed * 0.63 + phase * 2.1);
	VERTEX.xz += (wind_dir * sway + side * cross) * gust * sway_m * day_wind * h * h;
}

void fragment() {
	ALBEDO = albedo * COLOR.rgb * mix(1.0, wet_dark, day_wet);
	ROUGHNESS = roughness * mix(1.0, wet_rough, day_wet);
}
