// Terrain Kettle Ridge v2: ruhige, stilisierte Flaechen (Splat: R Gras, G Erde, B Waldboden, A Fels).
// Nur sehr grossflaechige, sanfte Variation - keine feinen Flecken.
shader_type spatial;
render_mode diffuse_burley;

uniform sampler2D splat : hint_default_black, filter_linear, repeat_disable;
uniform sampler2D noise_tex : filter_linear_mipmap, repeat_enable;
uniform vec4 c_grass : source_color = vec4(0.494, 0.608, 0.333, 1.0);
uniform vec4 c_grass_dry : source_color = vec4(0.62, 0.61, 0.37, 1.0);
uniform vec4 c_dirt : source_color = vec4(0.54, 0.43, 0.31, 1.0);
uniform vec4 c_forest_floor : source_color = vec4(0.30, 0.33, 0.21, 1.0);
uniform vec4 c_rock : source_color = vec4(0.47, 0.46, 0.43, 1.0);
uniform float variation = 0.06;

varying vec3 wpos;
void vertex() { wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz; }

void fragment() {
	vec4 s = texture(splat, UV);
	s = smoothstep(vec4(0.15), vec4(0.85), s);            // klarere Uebergaenge statt Matsch
	float n = texture(noise_tex, wpos.xz * 0.006).r;     // sehr grossflaechig
	vec3 grass = mix(c_grass.rgb, c_grass_dry.rgb, smoothstep(0.55, 0.8, n) * 0.6);
	vec3 col = grass * s.r + c_dirt.rgb * s.g + c_forest_floor.rgb * s.b + c_rock.rgb * s.a;
	col /= max(s.r + s.g + s.b + s.a, 0.001);
	col *= 1.0 + (n - 0.5) * variation * 2.0;
	ALBEDO = col;
	ROUGHNESS = 0.95;
	SPECULAR = 0.15;
}
