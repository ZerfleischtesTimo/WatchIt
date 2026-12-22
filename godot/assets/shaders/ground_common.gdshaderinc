// Bodenfarben, die Gelaende (terrain.gdshader) und Gras (grass_blade.gdshader) gleich rechnen muessen:
// Wiese mit trockenen und satten Flecken, Waldboden mit Moos, Nadelstreu und kahlen Stellen. Alles stueckweise
// konstant je Dreieck eines Welt-Rasters (Low-Poly-Flaechen statt Rauschen). GrassField.cs kopiert die Werte
// dieser Uniforms vom Gelaende-Material ins Gras-Material: Farben nur am Gelaende-Material aendern.
#include "res://assets/shaders/ground_noise.gdshaderinc"

uniform vec4 c_grass : source_color = vec4(0.45, 0.62, 0.29, 1.0);
uniform vec4 c_grass_dry : source_color = vec4(0.66, 0.65, 0.34, 1.0);
uniform vec4 c_grass_lush : source_color = vec4(0.33, 0.54, 0.26, 1.0);
uniform vec4 c_forest_floor : source_color = vec4(0.30, 0.33, 0.21, 1.0);
uniform vec4 c_moss : source_color = vec4(0.33, 0.44, 0.22, 1.0);
uniform vec4 c_needles : source_color = vec4(0.42, 0.33, 0.21, 1.0);
uniform vec4 c_forest_bare : source_color = vec4(0.24, 0.21, 0.16, 1.0);
uniform float patch_m = 7.0;          // Kantenlaenge der Wiesen-Dreiecke in Metern
uniform float patch_dry = 0.5;        // Staerke der trockenen Flecken 0..1
uniform float patch_lush = 0.6;       // Staerke der satten Flecken 0..1
uniform float floor_cell_m = 3.5;     // Kantenlaenge der Waldboden-Dreiecke
uniform float floor_moss = 0.85;      // Anteil Moos (0 = keins)
uniform float floor_needles = 0.7;    // Anteil Nadelstreu
uniform float floor_bare = 0.6;       // Anteil kahle Stellen

// Wiesenfarbe an einer Stelle (Welt-XZ): Grundton, zwei Stufen trocken, zwei Stufen satt.
vec3 gc_grass(vec2 xz) {
	vec2 c;
	vec3 id = gc_tri(xz, patch_m, c);
	float m = gc_vnoise(c / (patch_m * 3.0) + vec2(17.0, 5.0)) + (gc_hash(gc_key(id)) - 0.5) * 0.16;
	float dry = (step(0.56, m) + step(0.65, m)) * 0.5 * patch_dry;
	float lush = (step(m, 0.44) + step(m, 0.35)) * 0.5 * patch_lush;
	vec3 col = mix(c_grass.rgb, c_grass_dry.rgb, dry);
	return mix(col, c_grass_lush.rgb, lush);
}

// Waldbodenfarbe an einer Stelle. green: wie viel dort waechst (1 Moos, 0.6 Grundton, 0.3 Nadeln, 0 kahl).
vec3 gc_forest(vec2 xz, out float green) {
	vec2 c;
	vec3 id = gc_tri(xz, floor_cell_m, c);
	vec2 key = gc_key(id);
	float v = gc_vnoise(c / (floor_cell_m * 3.0) + vec2(5.3, 41.0)) + (gc_hash(key + vec2(71.0, 3.0)) - 0.5) * 0.3;
	float moss = step(1.0 - 0.45 * floor_moss, v);
	// Kahle Stellen sind einzelne Dreiecke, keine grossen Flaechen (sonst wirkt der Wald wie ein Acker).
	float bare = step(gc_hash(key + vec2(29.0, 83.0)), floor_bare * 0.35) * (1.0 - moss);
	float needles = step(gc_hash(key + vec2(13.0, 57.0)), floor_needles * 0.5) * (1.0 - moss) * (1.0 - bare);
	vec3 col = mix(c_forest_floor.rgb, c_needles.rgb, needles);
	col = mix(col, c_forest_bare.rgb, bare);
	col = mix(col, c_moss.rgb, moss);
	green = mix(mix(mix(0.7, 0.45, needles), 0.25, bare), 1.0, moss);
	return col;
}
