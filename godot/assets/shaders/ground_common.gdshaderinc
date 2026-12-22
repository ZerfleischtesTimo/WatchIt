// Bodenfarben, die Gelaende (terrain.gdshader) und Gras (grass_blade.gdshader) gleich rechnen muessen: Wiese mit trockenen und
// satten Flecken, Waldboden mit Moos, Nadelstreu und kahlen Stellen, alles weich ineinander. Die feine Struktur kommt im Gelaende
// aus Bildern. GrassField.cs kopiert die Werte dieser Uniforms vom Gelaende-Material ins Gras-Material: Farben nur dort aendern.
#include "res://assets/shaders/ground_noise.gdshaderinc"

uniform vec4 c_grass : source_color = vec4(0.45, 0.62, 0.29, 1.0);
uniform vec4 c_grass_dry : source_color = vec4(0.66, 0.65, 0.34, 1.0);
uniform vec4 c_grass_lush : source_color = vec4(0.33, 0.54, 0.26, 1.0);
uniform vec4 c_forest_floor : source_color = vec4(0.30, 0.33, 0.21, 1.0);
uniform vec4 c_moss : source_color = vec4(0.33, 0.44, 0.22, 1.0);
uniform vec4 c_needles : source_color = vec4(0.42, 0.33, 0.21, 1.0);
uniform vec4 c_forest_bare : source_color = vec4(0.24, 0.21, 0.16, 1.0);
uniform float patch_m = 7.0;          // Groesse der Wiesenflecken in Metern (kleinste Stufe)
uniform float patch_dry = 0.5;        // Staerke der trockenen Flecken 0..1
uniform float patch_lush = 0.6;       // Staerke der satten Flecken 0..1
uniform float floor_cell_m = 3.5;     // Groesse der Waldbodenflecken
uniform float floor_moss = 0.85;      // Anteil Moos (0 = keins)
uniform float floor_needles = 0.7;    // Anteil Nadelstreu
uniform float floor_bare = 0.6;       // Anteil kahle Stellen

// Wiesenfarbe an einer Stelle (Welt-XZ): Grundton, dazu trockene und satte Flecken aus zwei Rauschstufen.
vec3 gc_grass(vec2 xz) {
	float m = gc_vnoise(xz / (patch_m * 3.0) + vec2(17.0, 5.0)) * 0.65 + gc_vnoise(xz / patch_m + vec2(3.0, 51.0)) * 0.35;
	vec3 col = mix(c_grass.rgb, c_grass_dry.rgb, smoothstep(0.50, 0.74, m) * patch_dry);
	return mix(col, c_grass_lush.rgb, smoothstep(0.50, 0.28, m) * patch_lush);
}

// Waldbodenfarbe an einer Stelle. green: wie viel dort waechst (1 Moos, 0.7 Grundton, 0.45 Nadeln, 0.25 kahl).
vec3 gc_forest(vec2 xz, out float green) {
	float v = gc_vnoise(xz / (floor_cell_m * 3.0) + vec2(5.3, 41.0)) * 0.7 + gc_vnoise(xz / floor_cell_m + vec2(9.1, 2.7)) * 0.3;
	float n = gc_vnoise(xz / (floor_cell_m * 1.7) + vec2(61.0, 13.0));
	float b = gc_vnoise(xz / (floor_cell_m * 1.2) + vec2(27.0, 88.0));
	float moss = smoothstep(1.0 - 0.52 * floor_moss, 1.16 - 0.52 * floor_moss, v);
	float bare = smoothstep(1.0 - 0.45 * floor_bare, 1.12 - 0.45 * floor_bare, b) * (1.0 - moss);
	float needles = smoothstep(1.0 - 0.8 * floor_needles, 1.25 - 0.8 * floor_needles, n) * (1.0 - moss) * (1.0 - bare);
	vec3 col = mix(c_forest_floor.rgb, c_needles.rgb, needles);
	col = mix(col, c_forest_bare.rgb, bare);
	col = mix(col, c_moss.rgb, moss);
	green = mix(mix(mix(0.7, 0.45, needles), 0.25, bare), 1.0, moss);
	return col;
}
