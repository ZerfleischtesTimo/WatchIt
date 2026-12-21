// Fernwald / Bergzug, Low-Poly wie das Kerngelaende: Hoehenfarbe (Kronendach -> Fels) in flachen Dreiecksflaechen,
// ohne Texturrauschen. Detail kommt aus dem Dunst.
shader_type spatial;
render_mode diffuse_burley;

#include "res://assets/shaders/ground_noise.gdshaderinc"

uniform vec4 c_canopy : source_color = vec4(0.20, 0.30, 0.20, 1.0);
uniform vec4 c_canopy2 : source_color = vec4(0.27, 0.37, 0.24, 1.0);
uniform vec4 c_rock : source_color = vec4(0.52, 0.48, 0.45, 1.0);
uniform float rock_from = 230.0;
uniform float patch_m = 90.0;          // Bestaende und Lichtungen: Kantenlaenge der grossen Dreiecke
uniform float grain_m = 9.0;           // Korn, das von weitem wie Tannenspitzen liest
uniform float grain = 0.16;            // Staerke des Korns (+/- Anteil), drei Stufen
uniform float grain_fade_from_m = 450.0;
uniform float grain_fade_to_m = 1300.0;
uniform float facet = 0.6;             // Anteil flach schattierter Dreiecke
uniform float rock_band_m = 120.0;

varying vec3 wpos;

void vertex() {
	wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	float dist = length(VERTEX);
	vec3 flat_n = normalize(cross(dFdy(VERTEX), dFdx(VERTEX)));
	if (dot(flat_n, NORMAL) < 0.0) {
		flat_n = -flat_n;
	}
	NORMAL = normalize(mix(NORMAL, flat_n, facet));

	// Kronendach: grosse Dreiecksflecken in zwei Toenen, darin ein gestuftes Korn.
	vec2 pc;
	vec3 pid = gc_tri(wpos.xz, patch_m, pc);
	float patch = gc_vnoise(pc / (patch_m * 2.5) + vec2(3.0, 19.0)) + (gc_hash(gc_key(pid)) - 0.5) * 0.2;
	vec3 c = mix(c_canopy.rgb, c_canopy2.rgb, step(0.5, patch));
	vec2 gc;
	vec3 gid = gc_tri(wpos.xz, grain_m, gc);
	float g = floor(gc_hash(gc_key(gid) + vec2(7.0, 31.0)) * 3.0) * 0.5 - 0.5;
	c *= 1.0 + g * 2.0 * grain * (1.0 - smoothstep(grain_fade_from_m, grain_fade_to_m, dist));
	// Fels oberhalb der Waldgrenze; die Grenze springt je grossem Dreieck etwas.
	float rock_at = rock_from + (gc_hash(gc_key(pid) + vec2(43.0, 11.0)) - 0.5) * rock_band_m * 0.5;
	c = mix(c, c_rock.rgb, smoothstep(rock_at, rock_at + rock_band_m, wpos.y));
	ALBEDO = c;
	ROUGHNESS = 1.0;
}
