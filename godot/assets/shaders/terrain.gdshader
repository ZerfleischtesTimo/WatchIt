// Terrain Kettle Ridge: Splat (R Gras, G Erde, B Nadelstreu, A Fels) + Welt-Noise fuer Variation.
shader_type spatial;
render_mode diffuse_burley;

uniform sampler2D splat : hint_default_black, filter_linear, repeat_disable;
uniform sampler2D noise_tex : filter_linear_mipmap, repeat_enable;
uniform vec4 c_grass : source_color = vec4(0.47, 0.60, 0.33, 1.0);
uniform vec4 c_grass_dry : source_color = vec4(0.70, 0.64, 0.38, 1.0);
uniform vec4 c_dirt : source_color = vec4(0.52, 0.39, 0.27, 1.0);
uniform vec4 c_needles : source_color = vec4(0.30, 0.26, 0.19, 1.0);
uniform vec4 c_moss : source_color = vec4(0.26, 0.34, 0.20, 1.0);
uniform vec4 c_rock : source_color = vec4(0.55, 0.54, 0.50, 1.0);

varying vec3 wpos;
varying vec3 wnrm;

void vertex() {
	wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	wnrm = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
}

void fragment() {
	vec4 s = texture(splat, UV);
	float n_big = texture(noise_tex, wpos.xz * 0.012).r;
	float n_mid = texture(noise_tex, wpos.xz * 0.06).r;
	float n_fine = texture(noise_tex, wpos.xz * 0.45).r;
	vec3 grass = mix(c_grass.rgb, c_grass_dry.rgb, smoothstep(0.45, 0.8, n_big));
	vec3 floor_c = mix(c_needles.rgb, c_moss.rgb, smoothstep(0.4, 0.7, n_mid));
	vec3 col = grass * s.r + c_dirt.rgb * s.g + floor_c * s.b + c_rock.rgb * s.a;
	float total = max(s.r + s.g + s.b + s.a, 0.001);
	col /= total;
	col *= 0.86 + 0.28 * n_fine;
	ALBEDO = col;
	ROUGHNESS = 0.96;
	SPECULAR = 0.2;
}
