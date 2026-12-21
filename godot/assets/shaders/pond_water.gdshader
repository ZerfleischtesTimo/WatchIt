shader_type spatial;
render_mode blend_mix, cull_back, depth_draw_never, specular_schlick_ggx;

// Stilisiertes, ruhiges Wasser fuer den Weiher: Farbe nach Wassertiefe (aus dem Tiefenbild), heller Ufersaum,
// langsam wandernde Glanzflecken. Keine Texturen.
uniform vec3 color_shallow : source_color = vec3(0.36, 0.55, 0.50);
uniform vec3 color_deep : source_color = vec3(0.10, 0.25, 0.30);
uniform vec3 color_foam : source_color = vec3(0.80, 0.88, 0.84);
uniform float deep_m = 1.0;
uniform float foam_m = 0.12;
uniform float alpha_shallow = 0.55;
uniform float alpha_deep = 0.92;
uniform float ripple_m = 2.4;
uniform float ripple_speed = 0.25;
uniform float ripple_strength = 0.07;
uniform sampler2D depth_tex : hint_depth_texture, repeat_disable, filter_nearest;

varying vec3 wpos;

float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float vnoise(vec2 p) {
	vec2 i = floor(p); vec2 f = fract(p); f = f * f * (3.0 - 2.0 * f);
	return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), f.x), mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), f.x), f.y);
}

void vertex() { wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz; }

void fragment() {
	float d = texture(depth_tex, SCREEN_UV).r;
	vec4 view = INV_PROJECTION_MATRIX * vec4(SCREEN_UV * 2.0 - 1.0, d, 1.0);
	view.xyz /= view.w;
	float thick = max(VERTEX.z - view.z, 0.0);
	float deep = smoothstep(0.0, deep_m, thick);
	float foam = 1.0 - step(foam_m, thick);
	vec2 q = wpos.xz / ripple_m;
	float r = vnoise(q + vec2(TIME * ripple_speed, 0.0)) * vnoise(q * 1.7 - vec2(0.0, TIME * ripple_speed * 0.8));
	float glint = step(0.42, r) * ripple_strength;
	vec3 c = mix(color_shallow, color_deep, deep) + glint;
	ALBEDO = mix(c, color_foam, foam * 0.7);
	ALPHA = mix(mix(alpha_shallow, alpha_deep, deep), 0.85, foam);
	ROUGHNESS = 0.15;
	SPECULAR = 0.6;
}
