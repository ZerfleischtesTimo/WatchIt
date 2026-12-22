shader_type spatial;
render_mode blend_mix, cull_back, depth_draw_never, specular_schlick_ggx;

// Stilisiertes, ruhiges Wasser fuer den Weiher. Keine Texturen.
// - Farbe und Deckkraft nach Wassertiefe (aus dem Tiefenbild): flach leicht durchsichtig, tief fast deckend,
//   damit die kantigen Gelaendedreiecke am Grund nicht durchscheinen.
// - Fresnel: flach angeschaut spiegelt das Wasser den Himmel (color_sky) und wird deckend.
// - Sanfte Wellen biegen die Normale (Glanz zerfliesst statt ein greller Fleck), wenige weiche Glitzerpunkte.
// - Heller, unterbrochener Saum am Ufer.
// Alle Werte aus tuning.json -> pond (Pond.cs).
uniform vec3 color_shallow : source_color = vec3(0.30, 0.47, 0.40);
uniform vec3 color_deep : source_color = vec3(0.06, 0.18, 0.20);
uniform vec3 color_foam : source_color = vec3(0.80, 0.88, 0.84);
uniform vec3 color_sky : source_color = vec3(0.62, 0.78, 0.82);
uniform float deep_m = 1.0;
uniform float foam_m = 0.12;
uniform float alpha_shallow = 0.8;
uniform float alpha_deep = 0.97;
uniform float ripple_m = 2.4;
uniform float ripple_speed = 0.25;
uniform float ripple_strength = 0.07;
uniform float wave_m = 1.6;
uniform float wave_strength = 0.25;
uniform float fresnel_power = 4.0;
uniform float sky_mix = 0.55;
uniform float roughness = 0.22;
uniform float specular = 0.35;
uniform sampler2D depth_tex : hint_depth_texture, repeat_disable, filter_nearest;

varying vec3 wpos;

float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float vnoise(vec2 p) {
	vec2 i = floor(p); vec2 f = fract(p); f = f * f * (3.0 - 2.0 * f);
	return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), f.x), mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), f.x), f.y);
}

// Zwei gegenlaeufig wandernde Rauschfelder ergeben eine ruhige Wellenhoehe.
float waves(vec2 p, float t) {
	return vnoise(p + vec2(t, t * 0.4)) * 0.6 + vnoise(p * 1.9 - vec2(t * 0.7, -t * 0.5)) * 0.4;
}

void vertex() { wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz; }

void fragment() {
	// Wassertiefe entlang der Blickrichtung
	float d = texture(depth_tex, SCREEN_UV).r;
	vec4 view = INV_PROJECTION_MATRIX * vec4(SCREEN_UV * 2.0 - 1.0, d, 1.0);
	view.xyz /= view.w;
	float thick = max(VERTEX.z - view.z, 0.0);
	float deep = smoothstep(0.0, deep_m, thick);

	// Wellen-Normale aus dem Gefaelle der Wellenhoehe (Welt), dann in den Blickraum
	float t = TIME * ripple_speed;
	vec2 q = wpos.xz / wave_m;
	float e = 0.15;
	float h = waves(q, t);
	vec2 grad = vec2(waves(q + vec2(e, 0.0), t) - h, waves(q + vec2(0.0, e), t) - h) / e;
	vec3 n_world = normalize(vec3(-grad.x * wave_strength, 1.0, -grad.y * wave_strength));
	NORMAL = normalize((VIEW_MATRIX * vec4(n_world, 0.0)).xyz);

	float fres = pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), fresnel_power);

	// Unterbrochener Ufersaum
	float jag = vnoise(wpos.xz * 3.0 + vec2(t * 0.5, 0.0)) - 0.5;
	float foam = 1.0 - smoothstep(foam_m * 0.4, foam_m, thick + jag * foam_m * 0.8);

	// Wenige, weiche Glitzerpunkte
	vec2 r_uv = wpos.xz / ripple_m;
	float r = vnoise(r_uv + vec2(t, 0.0)) * vnoise(r_uv * 1.7 - vec2(0.0, t * 0.8));
	float glint = smoothstep(0.40, 0.48, r) * ripple_strength;

	vec3 c = mix(color_shallow, color_deep, deep);
	c = mix(c, color_sky, fres * sky_mix) + glint;
	ALBEDO = mix(c, color_foam, foam * 0.7);
	ALPHA = clamp(max(mix(alpha_shallow, alpha_deep, deep), fres) , 0.0, 1.0);
	ALPHA = mix(ALPHA, 0.9, foam);
	ROUGHNESS = roughness;
	SPECULAR = specular;
}
