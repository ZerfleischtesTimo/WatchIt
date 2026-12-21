// Forstweg v2: saubere Flaechen (Erde, leicht dunklere Spuren, grasiger Mittelstreifen), weicher Rand.
shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_burley;

uniform vec4 c_dirt : source_color = vec4(0.58, 0.46, 0.33, 1.0);
uniform vec4 c_rut : source_color = vec4(0.48, 0.37, 0.26, 1.0);
uniform vec4 c_mid : source_color = vec4(0.52, 0.56, 0.32, 1.0);
uniform sampler2D noise_tex : filter_linear_mipmap, repeat_enable;

varying vec3 wpos;
void vertex() { wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz; }

void fragment() {
	// COLOR.r: 0 = Rand, COLOR.g kodiert Zone (wird aus der Vertexfarbe abgeleitet): dunkel = Spur, gruen = Mitte
	vec3 vc = pow(COLOR.rgb, vec3(2.2));
	float rut = smoothstep(0.03, 0.0, abs(vc.r - 0.026));     // Spur-Vertexfarbe (sehr dunkel)
	float mid = smoothstep(0.0, 0.012, vc.g - vc.r);           // gruenlicher Mittelstreifen
	vec3 col = mix(c_dirt.rgb, c_rut.rgb, rut);
	col = mix(col, c_mid.rgb, mid);
	col *= 0.97 + 0.06 * texture(noise_tex, wpos.xz * 0.05).r;
	ALBEDO = col;
	ALPHA = smoothstep(0.0, 0.6, COLOR.a);
	ROUGHNESS = 0.97;
	SPECULAR = 0.1;
}
