// Terrain Kettle Ridge v3, Low-Poly: flache Farbflaechen statt Texturrauschen (Splat: R Gras, G Erde, B Waldboden, A Fels).
// - Jedes Dreieck wird flach schattiert (Normale aus den Ableitungen der Lage), in der Ferne weich, damit nichts flimmert.
// - Bodenart je Pixel aus der Splat-Karte, aber hart entschieden; die Schwelle wackelt je Facette -> leicht gezackte Kanten.
// - Wiesen- und Waldflecken kommen aus ground_common.gdshaderinc (gleiche Rechnung wie im Gras-Shader).
// - Dazu 4 Helligkeitsstufen je Zelle eines Dreiecksrasters (an den Gelaende-Dreiecken ausgerichtet) und ein Hauch je Facette.
shader_type spatial;
render_mode diffuse_burley;

#include "res://assets/shaders/ground_common.gdshaderinc"

uniform sampler2D splat : hint_default_black, filter_linear, repeat_disable;
uniform vec4 c_dirt : source_color = vec4(0.54, 0.43, 0.31, 1.0);
uniform vec4 c_rock : source_color = vec4(0.47, 0.46, 0.43, 1.0);
uniform float variation = 0.07;        // Helligkeitsstufen je Zelle (+/- Anteil)
uniform float tone_cell_m = 3.0;       // Kantenlaenge der Ton-Zellen
uniform float facet_tone = 0.03;       // zusaetzlicher Hauch je Gelaende-Dreieck
uniform float edge_jitter = 0.18;      // wie stark die Grenze zwischen Bodenarten je Facette springt
uniform float edge_soft = 0.03;        // Breite der Kante (klein = hart)
uniform float facet = 1.0;             // 1 = flach schattierte Dreiecke, 0 = weiche Normalen
uniform float facet_fade_from_m = 140.0;
uniform float facet_fade_to_m = 320.0;
uniform float tone_fade_from_m = 90.0;
uniform float tone_fade_to_m = 240.0;

varying vec3 wpos;
varying flat vec3 fpos;   // Lage des fuehrenden Eckpunkts: je Dreieck konstant

void vertex() {
	wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	fpos = wpos;
}

void fragment() {
	float dist = length(VERTEX);
	float near_facet = 1.0 - smoothstep(facet_fade_from_m, facet_fade_to_m, dist);
	float near_tone = 1.0 - smoothstep(tone_fade_from_m, tone_fade_to_m, dist);

	// Flache Normale des Dreiecks, zur weichen Normale hin ausgerichtet (unabhaengig von der Drehrichtung).
	vec3 flat_n = normalize(cross(dFdy(VERTEX), dFdx(VERTEX)));
	if (dot(flat_n, NORMAL) < 0.0) {
		flat_n = -flat_n;
	}
	NORMAL = normalize(mix(NORMAL, flat_n, facet * near_facet));

	// Bodenart: hoechstes Gewicht gewinnt, Schwelle springt je Facette.
	vec2 k = round(fpos.xz * 0.8) + round(fpos.y * 8.0);
	vec4 jit = vec4(gc_hash(k + vec2(11.0, 3.0)), gc_hash(k + vec2(23.0, 7.0)), gc_hash(k + vec2(37.0, 13.0)), gc_hash(k + vec2(51.0, 29.0))) - 0.5;
	vec4 w = texture(splat, UV) + jit * edge_jitter * near_tone;
	float top = max(max(w.r, w.g), max(w.b, w.a));
	vec4 sel = smoothstep(vec4(top - max(edge_soft, 0.001)), vec4(top), w);

	float green;
	vec3 grass = gc_grass(wpos.xz);
	vec3 forest = gc_forest(wpos.xz, green);
	vec3 col = grass * sel.r + c_dirt.rgb * sel.g + forest * sel.b + c_rock.rgb * sel.a;
	col /= max(sel.r + sel.g + sel.b + sel.a, 0.001);

	// Vier Helligkeitsstufen je Ton-Zelle (aus der Facettenlage, also entlang der Gelaende-Dreiecke begrenzt).
	vec2 tc;
	vec3 tid = gc_tri(fpos.xz, tone_cell_m, tc);
	float tone = floor(gc_hash(gc_key(tid) + vec2(3.0, 91.0)) * 4.0) / 3.0;
	float fine = gc_hash(k + vec2(5.0, 67.0));
	col *= 1.0 + ((tone - 0.5) * 2.0 * variation + (fine - 0.5) * 2.0 * facet_tone) * near_tone;

	ALBEDO = col;
	ROUGHNESS = 0.95;
	SPECULAR = 0.1;
}
