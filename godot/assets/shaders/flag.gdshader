shader_type spatial;
render_mode cull_disabled;

// Fahne am Mast: Das Tuch haengt vom Ursprung aus nach +X (length_m lang) und nach unten (height_m hoch). Wellen laufen nach
// aussen und wachsen dorthin; bei wenig Wind haengt das Ende durch. striped 1 = Streifen (Rueckfall ohne Modell), sonst Farbe des Modells.
uniform float length_m = 1.3;
uniform float height_m = 0.8;
uniform float striped = 0.0;
uniform vec3 color_a : source_color = vec3(0.7, 0.27, 0.2);
uniform vec3 color_b : source_color = vec3(0.9, 0.85, 0.72);
uniform vec3 albedo : source_color = vec3(1.0);
uniform float vertex_tint = 0.0; // 1 = Vertexfarbe des Modells zaehlt mit
uniform float roughness = 0.95;
uniform float metallic = 0.0;
uniform sampler2D albedo_tex : source_color, hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable;
uniform float wave_m = 0.12;
uniform float waves = 1.4;
uniform float speed = 5.0;
uniform float sag_m = 0.35;
global uniform float day_wind;   // Windstaerke des Wetters (1 = normal)
varying float down;

void vertex() {
	float wind = clamp(day_wind, 0.2, 2.5);
	float x = clamp(VERTEX.x / length_m, 0.0, 1.0);
	down = clamp(-VERTEX.y / height_m, 0.0, 1.0);
	float phase = x * waves * 6.2832 - TIME * speed * (0.6 + 0.4 * wind);
	VERTEX.z += sin(phase + down * 0.7) * wave_m * x * sqrt(wind);
	VERTEX.y -= sag_m * x * x / (0.5 + wind);
	NORMAL = normalize(NORMAL + vec3(-cos(phase) * wave_m * waves * 6.2832 * x * 0.5 * sign(NORMAL.z), 0.0, 0.0));
}

void fragment() {
	vec3 stripes = mix(color_a, color_b, step(0.34, down) * step(down, 0.66));
	ALBEDO = mix(albedo * texture(albedo_tex, UV).rgb * mix(vec3(1.0), COLOR.rgb, vertex_tint), stripes, striped);
	ROUGHNESS = roughness;
	METALLIC = metallic;
}
