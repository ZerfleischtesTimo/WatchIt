// Forstweg: Vertex-Farbe (Fahrspuren dunkel, Mittelstreifen grasig), Alpha am Rand weich ins Gelaende.
shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_burley;

uniform sampler2D noise_tex : filter_linear_mipmap, repeat_enable;

varying vec3 wpos;
void vertex() { wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz; }

void fragment() {
	float n = texture(noise_tex, wpos.xz * 0.35).r;
	float n2 = texture(noise_tex, wpos.xz * 0.08).r;
	vec3 col = pow(COLOR.rgb, vec3(2.2)) * (0.85 + 0.3 * n);   // Vertex-Farben sind sRGB-authored
	ALBEDO = col;
	ALPHA = clamp(COLOR.a * (0.75 + 0.5 * n2), 0.0, 1.0);
	ROUGHNESS = 0.97;
	SPECULAR = 0.2;
}
