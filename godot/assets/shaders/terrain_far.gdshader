// Fernwald / Bergzug: einfache Hoehenfarbe (Kronendach -> Fels), Detail kommt aus dem Dunst.
shader_type spatial;
render_mode diffuse_burley;
uniform sampler2D noise_tex : filter_linear_mipmap, repeat_enable;
uniform vec4 c_canopy : source_color = vec4(0.20, 0.30, 0.20, 1.0);
uniform vec4 c_canopy2 : source_color = vec4(0.27, 0.37, 0.24, 1.0);
uniform vec4 c_rock : source_color = vec4(0.52, 0.48, 0.45, 1.0);
uniform float rock_from = 230.0;
varying vec3 wpos;
void vertex() { wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz; }
void fragment() {
	float n = texture(noise_tex, wpos.xz * 0.004).r;
	vec3 c = mix(c_canopy.rgb, c_canopy2.rgb, n);
	c = mix(c, c_rock.rgb, smoothstep(rock_from, rock_from + 120.0, wpos.y));
	ALBEDO = c * (0.85 + 0.3 * texture(noise_tex, wpos.xz * 0.03).r);
	ROUGHNESS = 1.0;
}
