// Terrain Kettle Ridge v4: gezeichnete Bodenbilder (tools/textures/gen_ground.py) mal Flecken-Farbe.
// Splat: R Gras, G Erde, B Waldboden, A Fels. Die Bilder wirken als Faktor um ihren Mittelwert (mean_*), die Farbe kommt aus den
// c_*-Werten und ground_common.gdshaderinc (gleiche Rechnung wie im Gras-Shader).
// - Uebergaenge: weich nach Splat, von der Helligkeit der Bilder und einem Rauschen zerfranst (Halme ueber Erde, Erde zwischen Nadeln).
// - Zwei Massstaebe, der grobe gedreht: kein sichtbares Kachelmuster. In der Ferne blendet das Detail aus.
shader_type spatial;
render_mode diffuse_burley;

#include "res://assets/shaders/ground_common.gdshaderinc"

uniform sampler2D splat : hint_default_black, filter_linear, repeat_disable;
uniform sampler2D meadow_tex : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D meadow_nrm : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D forest_tex : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D forest_nrm : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D soil_tex : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D soil_nrm : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D rock_tex : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform vec3 mean_meadow = vec3(0.4223, 0.4430, 0.1276);
uniform vec3 mean_forest = vec3(0.2376, 0.1462, 0.0657);
uniform vec3 mean_soil = vec3(0.2835, 0.1858, 0.1105);
uniform vec3 mean_rock = vec3(0.5688, 0.5391, 0.4913);
uniform vec4 c_dirt : source_color = vec4(0.54, 0.43, 0.31, 1.0);
uniform vec4 c_rock : source_color = vec4(0.47, 0.46, 0.43, 1.0);
uniform float meadow_m = 2.6;          // Kachelgroesse in Metern
uniform float forest_m = 3.2;
uniform float soil_m = 3.0;
uniform float rock_m = 3.0;
uniform float detail = 0.85;           // Staerke der Bilder (0 = nur Farbflecken)
uniform float detail_fade_from_m = 45.0;
uniform float detail_fade_to_m = 190.0;
uniform float macro = 0.35;            // Anteil der groben, gedrehten Wiederholung
uniform float bump = 0.9;
uniform float bump_fade_m = 40.0;
uniform float edge_fray = 0.55;        // wie stark Bild und Rauschen die Grenze zwischen Bodenarten zerfransen
uniform float edge_soft = 0.16;        // Breite des Uebergangs in Splat-Anteilen
uniform float variation = 0.10;        // grosse, weiche Helligkeitsflecken (+/- Anteil)
uniform float variation_m = 14.0;
// Naesse (global day_wet aus dem Wetter, World/DayLight.Weather.cs): Helligkeit und Rauheit bei ganz nass.
global uniform float day_wet;
global uniform vec4 day_haze : source_color;   // Dunstfarbe (bei Regen grau): spiegelt sich in den Pfuetzen
uniform float puddle_sky = 0.4;       // Anteil Himmel im Pfuetzen-Ton
uniform float puddle_sky_level = 0.55; // Helligkeit des gespiegelten Himmels
uniform float wet_dark_grass = 0.86;
uniform float wet_dark_soil = 0.6;     // Erde und Waldboden
uniform float wet_dark_rock = 0.7;
uniform float wet_rough_grass = 0.75;
uniform float wet_rough_soil = 0.5;
uniform float wet_rough_rock = 0.32;
uniform float wet_specular = 0.35;
uniform float puddle_m = 9.0;          // Groesse der Pfuetzen-Flecken (Rauschen)
uniform float puddle_cover = 0.74;     // Rauschwert, ab dem Erde zur Pfuetze wird (groesser = weniger)
uniform float puddle_from = 0.55;      // ab dieser Naesse entstehen Pfuetzen
uniform float puddle_dark = 0.55;
uniform float puddle_rough = 0.04;

varying vec3 wpos;
varying vec3 wnrm;

void vertex() {
	wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	wnrm = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
}

// Bild als Faktor um den Mittelwert, in zwei Massstaeben.
vec3 ground_detail(sampler2D tex, vec3 mean, vec2 uv) {
	vec2 turned = vec2(uv.x * 0.21 - uv.y * 0.13, uv.x * 0.13 + uv.y * 0.21);
	return mix(texture(tex, uv).rgb, texture(tex, turned).rgb, macro) / mean;
}

void fragment() {
	float dist = length(VERTEX);
	float near = detail * (1.0 - smoothstep(detail_fade_from_m, detail_fade_to_m, dist));
	float near_bump = bump * (1.0 - smoothstep(bump_fade_m * 0.5, bump_fade_m, dist));
	vec2 xz = wpos.xz;

	vec3 d_grass = ground_detail(meadow_tex, mean_meadow, xz / meadow_m);
	vec3 d_forest = ground_detail(forest_tex, mean_forest, xz / forest_m);
	vec3 d_soil = ground_detail(soil_tex, mean_soil, xz / soil_m);
	vec4 raw = texture(splat, UV);
	vec3 d_rock = vec3(1.0);
	if (raw.a > 0.02) {                // Fels: von oben und von den Seiten, sonst verschmiert er am Hang
		vec3 b = pow(abs(wnrm), vec3(4.0));
		b /= b.x + b.y + b.z;
		d_rock = (texture(rock_tex, xz / rock_m).rgb * b.y + texture(rock_tex, wpos.zy / rock_m).rgb * b.x + texture(rock_tex, wpos.xy / rock_m).rgb * b.z) / mean_rock;
	}

	// Bodenart: Gewicht plus Fransen aus Bildhelligkeit und Rauschen, dann weicher Uebergang um das hoechste Gewicht.
	float fray = gc_vnoise(xz * 0.9) - 0.5 + (gc_vnoise(xz * 3.1 + 7.0) - 0.5) * 0.6;
	vec4 h = vec4(d_grass.g - 1.0 + fray, -(d_soil.g - 1.0) - fray, d_forest.g - 1.0 - fray * 0.6, d_rock.g - 1.0);
	vec4 w = raw + clamp(h, -0.6, 0.6) * edge_fray * step(vec4(0.02), raw) * mix(0.35, 1.0, near);
	float top = max(max(w.r, w.g), max(w.b, w.a));
	vec4 sel = smoothstep(vec4(top - edge_soft), vec4(top), w);
	sel /= max(sel.r + sel.g + sel.b + sel.a, 0.001);

	float green;
	vec3 forest = gc_forest(xz, green);
	// Moos und Grundton zeigen Halme statt Nadeln.
	vec3 d_floor = mix(d_forest, d_grass, smoothstep(0.72, 0.95, green));
	vec3 col = gc_grass(xz) * mix(vec3(1.0), d_grass, near) * sel.r + c_dirt.rgb * mix(vec3(1.0), d_soil, near) * sel.g
		+ forest * mix(vec3(1.0), d_floor, near) * sel.b + c_rock.rgb * mix(vec3(1.0), d_rock, near) * sel.a;
	float v = gc_vnoise(xz / variation_m + 4.0) * 0.6 + gc_vnoise(xz / (variation_m * 0.31) + 9.0) * 0.4;
	col *= 1.0 + (v - 0.5) * 2.0 * variation;

	if (near_bump > 0.01) {
		vec2 n = (texture(meadow_nrm, xz / meadow_m).xy * sel.r + texture(forest_nrm, xz / forest_m).xy * sel.b + texture(soil_nrm, xz / soil_m).xy * sel.g + vec2(0.5) * sel.a) * 2.0 - 1.0;
		NORMAL = normalize(NORMAL + (VIEW_MATRIX * vec4(n.x, 0.0, -n.y, 0.0)).xyz * near_bump);
	}

	// Naesse: Erde und Waldboden dunkeln stark, Wiese wenig, Fels glaenzt. Pfuetzen nur auf Erde und nur in der Naehe.
	float wet_dark = sel.r * wet_dark_grass + (sel.g + sel.b) * wet_dark_soil + sel.a * wet_dark_rock;
	float wet_rough = sel.r * wet_rough_grass + (sel.g + sel.b) * wet_rough_soil + sel.a * wet_rough_rock;
	float puddle = sel.g * (1.0 - smoothstep(90.0, 240.0, dist)) * smoothstep(puddle_from, 1.0, day_wet)
		* smoothstep(puddle_cover, puddle_cover + 0.03, gc_vnoise(xz / puddle_m + vec2(31.0, 7.0)));
	col *= mix(1.0, wet_dark, day_wet);
	col = mix(col, mix(col * puddle_dark, day_haze.rgb * puddle_sky_level, puddle_sky), puddle);
	NORMAL = normalize(mix(NORMAL, (VIEW_MATRIX * vec4(0.0, 1.0, 0.0, 0.0)).xyz, puddle));

	ALBEDO = col;
	ROUGHNESS = mix(mix(0.95, wet_rough, day_wet), puddle_rough, puddle);
	SPECULAR = mix(0.1, wet_specular, day_wet);
}
