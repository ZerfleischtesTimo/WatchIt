// Terrain Kettle Ridge v2: ruhige, stilisierte Flaechen (Splat: R Gras, G Erde, B Waldboden, A Fels).
// Grossflaechige, sanfte Variation plus mittlere Flecken (trocken / satt) mit weicher Kante - keine feinen Flecken.
shader_type spatial;
render_mode diffuse_burley;

uniform sampler2D splat : hint_default_black, filter_linear, repeat_disable;
uniform sampler2D noise_tex : filter_linear_mipmap, repeat_enable;
uniform vec4 c_grass : source_color = vec4(0.494, 0.608, 0.333, 1.0);
uniform vec4 c_grass_dry : source_color = vec4(0.62, 0.61, 0.37, 1.0);
uniform vec4 c_dirt : source_color = vec4(0.54, 0.43, 0.31, 1.0);
uniform vec4 c_forest_floor : source_color = vec4(0.30, 0.33, 0.21, 1.0);
uniform vec4 c_rock : source_color = vec4(0.47, 0.46, 0.43, 1.0);
uniform vec4 c_grass_lush : source_color = vec4(0.36, 0.52, 0.30, 1.0);
uniform vec4 c_moss : source_color = vec4(0.33, 0.44, 0.22, 1.0);
uniform vec4 c_needles : source_color = vec4(0.42, 0.33, 0.21, 1.0);
uniform vec4 c_forest_bare : source_color = vec4(0.24, 0.21, 0.16, 1.0);
uniform float floor_moss = 0.85;
uniform float floor_needles = 0.7;
uniform float floor_bare = 0.6;
uniform float variation = 0.10;
uniform float patch_dry = 0.45;
uniform float patch_lush = 0.55;

varying vec3 wpos;
void vertex() { wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz; }

void fragment() {
	vec4 s = texture(splat, UV);
	s = smoothstep(vec4(0.15), vec4(0.85), s);            // klarere Uebergaenge statt Matsch
	float n = texture(noise_tex, wpos.xz * 0.006).r;     // sehr grossflaechig
	// Mittlere Flecken (rund 10 bis 20 m): trockene Stellen und sattere Mulden, mit weicher Kante statt Rauschen.
	float m = texture(noise_tex, wpos.zx * 0.031 + vec2(0.37, 0.11)).r;
	float dry = clamp(smoothstep(0.55, 0.8, n) * 0.6 + smoothstep(0.56, 0.66, m) * patch_dry, 0.0, 1.0);
	vec3 grass = mix(c_grass.rgb, c_grass_dry.rgb, dry);
	grass = mix(grass, c_grass_lush.rgb, smoothstep(0.44, 0.34, m) * patch_lush);
	// Waldboden: Nadelstreu als Grundton, darin Moospolster (gruen, weich begrenzt) und kahle, dunklere Erdstellen.
	// Zwei Massstaebe: Flecken von rund 6 bis 12 m und kleinere von 2 bis 4 m, damit es aus der Naehe nicht leer wirkt.
	float f1 = texture(noise_tex, wpos.xz * 0.047 + vec2(0.71, 0.23)).r;
	float f2 = texture(noise_tex, wpos.zx * 0.17 + vec2(0.13, 0.59)).r;
	float moss = smoothstep(0.52, 0.6, f1 * 0.7 + f2 * 0.3) * floor_moss;
	float bare = smoothstep(0.42, 0.34, f1 * 0.55 + f2 * 0.45) * floor_bare;
	vec3 forest = mix(c_forest_floor.rgb, c_moss.rgb, moss);
	forest = mix(forest, c_needles.rgb, smoothstep(0.45, 0.6, f2) * floor_needles * (1.0 - moss));
	forest = mix(forest, c_forest_bare.rgb, bare * (1.0 - moss));
	vec3 col = grass * s.r + c_dirt.rgb * s.g + forest * s.b + c_rock.rgb * s.a;
	col /= max(s.r + s.g + s.b + s.a, 0.001);
	col *= 1.0 + (n - 0.5) * variation * 2.0;
	ALBEDO = col;
	ROUGHNESS = 0.95;
	SPECULAR = 0.15;
}
