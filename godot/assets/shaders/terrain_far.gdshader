// Fernwald und Bergzug. Unten Kronendach aus Bestaenden, Lichtungen und Baumspitzen, darueber Krummholz und Alpwiese,
// Felswaende mit Baendern und Rinnen, Schutthalden, Schnee an den Graten. Das Relief (Rinnen, Kronen) steckt in der Normalen,
// damit Sonne und Schatten es zeichnen; die Hoehen des Netzes (18.75 m Raster) bleiben, wie sie sind.
shader_type spatial;
render_mode diffuse_burley;

#include "res://assets/shaders/ground_noise.gdshaderinc"

uniform vec4 c_canopy : source_color = vec4(0.13, 0.27, 0.17, 1.0);
uniform vec4 c_canopy2 : source_color = vec4(0.20, 0.36, 0.20, 1.0);
uniform vec4 c_birch : source_color = vec4(0.42, 0.44, 0.16, 1.0);    // helle Laubbestaende
uniform vec4 c_glade : source_color = vec4(0.40, 0.47, 0.22, 1.0);    // Lichtungen, Alpwiese
uniform vec4 c_rock : source_color = vec4(0.52, 0.48, 0.45, 1.0);
uniform vec4 c_rock_dark : source_color = vec4(0.27, 0.27, 0.31, 1.0);
uniform vec4 c_scree : source_color = vec4(0.60, 0.55, 0.49, 1.0);
uniform vec4 c_snow : source_color = vec4(0.93, 0.95, 1.0, 1.0);
uniform float rock_from = 230.0;       // Waldgrenze (m)
uniform float rock_band_m = 120.0;     // Uebergang Wald -> Fels
uniform float snow_from = 430.0;       // Schnee ab hier, wo es nicht zu steil ist
uniform float stand_m = 150.0;         // Groesse der Baumbestaende
uniform float crown_m = 7.5;           // Abstand der Baumspitzen
uniform float crown_fade_m = 1500.0;   // so weit sind einzelne Spitzen zu sehen
uniform float relief = 1.0;            // Staerke der Rinnen in der Normalen

varying vec3 wpos;
varying vec3 wnormal;

void vertex() {
	wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	wnormal = normalize(MODEL_NORMAL_MATRIX * NORMAL);
}

float fold(vec2 p) {
	return 1.0 - abs(gc_vnoise(p) * 2.0 - 1.0);
}

// Rinnen und Rippen (m): gefaltetes Rauschen, von groben Couloirs bis zu Felsrippen
float crags(vec2 p) {
	vec2 q = p + vec2(gc_vnoise(p / 140.0), gc_vnoise(p / 140.0 + 9.0)) * 70.0;
	return fold(q / 210.0) * 60.0 + fold(q / 84.0 + 3.7) * 26.0 + fold(q / 31.0 + 8.1) * 9.0;
}

// Baumspitze: Kegel je Zelle eines versetzten Rasters, 0 am Rand, 1 in der Mitte; z = Zufall des Baums
vec2 crown(vec2 p) {
	vec2 q = p / crown_m;
	q.x += 0.5 * mod(floor(q.y), 2.0);
	vec2 id = floor(q);
	vec2 jitter = vec2(gc_hash(id + 3.1), gc_hash(id + 17.7)) * 0.4 - 0.2;
	float d = length(q - id - 0.5 - jitter);
	return vec2(clamp(1.0 - d * 1.7, 0.0, 1.0), gc_hash(id + 41.0));
}

void fragment() {
	float dist = length(VERTEX);
	vec2 p = wpos.xz;
	float slope = 1.0 - clamp(wnormal.y, 0.0, 1.0);
	float broad = gc_vnoise(p / stand_m) * 0.6 + gc_vnoise(p / (stand_m * 0.37) + 5.0) * 0.4;
	float edge = (broad - 0.5) * rock_band_m;
	float rock = smoothstep(rock_from - 0.25 * rock_band_m, rock_from + 0.75 * rock_band_m, wpos.y + edge + slope * 110.0);

	// Relief: Rinnen wachsen mit der Hoehe, im Wald bleibt nur ein Rest
	float e = 6.0 + dist * 0.004;
	float h0 = crags(p);
	vec2 grad = vec2(crags(p + vec2(e, 0.0)) - h0, crags(p + vec2(0.0, e)) - h0) / e;
	float amount = relief * mix(0.18, 1.0, rock) * smoothstep(0.02, 0.30, slope + rock * 0.12);
	vec3 n = normalize(wnormal - vec3(grad.x, 0.0, grad.y) * amount);
	float steep = 1.0 - n.y;

	// Kronendach
	vec3 forest = mix(c_canopy.rgb, c_canopy2.rgb, smoothstep(0.30, 0.70, broad));
	float birch = smoothstep(0.68, 0.76, gc_vnoise(p / 96.0 + 31.0)) * (1.0 - rock);
	forest = mix(forest, c_birch.rgb, birch * 0.55);
	float near = 1.0 - smoothstep(crown_fade_m * 0.45, crown_fade_m, dist);
	vec2 cr = crown(p);
	forest *= mix(0.86, mix(0.48, 1.22, cr.x) * mix(0.86, 1.14, cr.y), near);
	float glade = smoothstep(0.70, 0.78, gc_vnoise(p / 170.0 + 71.0)) * (1.0 - smoothstep(0.10, 0.22, slope));
	forest = mix(forest, c_glade.rgb * mix(0.9, 1.1, gc_vnoise(p / 12.0)), glade * 0.75);

	// Fels: Baender in der Senkrechten, dunkle Rinnen; flache Stellen Alpwiese, am Wandfuss Schutt
	float strata = gc_vnoise(vec2(wpos.y / 9.0 + gc_vnoise(p / 60.0) * 5.0, broad * 4.0));
	vec3 stone = mix(c_rock_dark.rgb, c_rock.rgb, smoothstep(0.12, 0.85, strata * 0.55 + h0 / 95.0 * 0.60));
	float ledge = 1.0 - smoothstep(0.16, 0.34, steep + (gc_vnoise(p / 22.0) - 0.5) * 0.16);
	float high = smoothstep(rock_from + rock_band_m, rock_from + rock_band_m * 2.2, wpos.y + edge);
	stone = mix(stone, mix(c_glade.rgb * 0.85, c_scree.rgb, high), ledge * 0.85);
	float snow = smoothstep(snow_from - 30.0, snow_from + 70.0, wpos.y + edge * 0.7 - h0 * 0.35) * (1.0 - smoothstep(0.34, 0.60, steep));
	stone = mix(stone, c_snow.rgb, snow);

	ALBEDO = mix(forest, stone, rock);
	NORMAL = normalize((VIEW_MATRIX * vec4(n, 0.0)).xyz);
	ROUGHNESS = 1.0;
	SPECULAR = 0.15;
}
