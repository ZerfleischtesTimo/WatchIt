// Bach (Brook.cs). Fliessendes, klares Wasser: Streifen ziehen mit der Stroemung, an steilen Stellen wird es weiss.
// UV.x = Meter ab Quelle, UV.y = quer (-1..1 = Ufer), UV2.x = halbe Breite, UV2.y = Gefaelle 0..1 (brook.res, bake_world.gd).
// Werte: tuning.json -> brook.
shader_type spatial;
render_mode blend_mix, cull_back, depth_draw_never, specular_schlick_ggx;

uniform vec3 color_shallow : source_color = vec3(0.30, 0.44, 0.36);
uniform vec3 color_deep : source_color = vec3(0.06, 0.20, 0.22);
uniform vec3 color_foam : source_color = vec3(0.86, 0.93, 0.92);
uniform float alpha_shallow = 0.35;
uniform float alpha_deep = 0.82;
uniform float flow_mps = 0.7;
uniform float rush_mps = 1.8;
uniform float wave_strength = 0.16;
uniform float foam_bank = 0.35;
uniform float roughness = 0.12;
uniform float specular = 0.5;

#include "res://assets/shaders/ground_noise.gdshaderinc"

// Zwei versetzte Phasen, damit sich das Muster trotz wechselndem Tempo nie auseinanderzieht
float flowing(vec2 p, float speed, float t) {
	float a = fract(t), b = fract(t + 0.5);
	float na = gc_vnoise(p - vec2(a * speed, 0.0)) * 0.65 + gc_vnoise((p - vec2(a * speed * 1.3, 0.0)) * 2.3 + 5.0) * 0.35;
	float nb = gc_vnoise(p + 37.0 - vec2(b * speed, 0.0)) * 0.65 + gc_vnoise((p + 37.0 - vec2(b * speed * 1.3, 0.0)) * 2.3 + 5.0) * 0.35;
	return mix(na, nb, abs(a * 2.0 - 1.0));
}

void fragment() {
	float rush = UV2.y;
	float across = UV.y;
	float mid = 1.0 - across * across;                        // 1 in der Mitte, 0 am Ufer, negativ darunter im Boden
	float bank = gc_vnoise(vec2(UV.x * 1.7, across * 2.0)) * 0.35;
	float deep = smoothstep(0.05, 0.9, mid - bank * 0.6) * (1.0 - rush * 0.6);

	// Stroemung: laengs gestreckt, in der Mitte schneller
	float speed = mix(flow_mps, rush_mps, rush) * mix(0.55, 1.0, clamp(mid, 0.0, 1.0)) * 1.6;
	vec2 p = vec2(UV.x * 0.8, across * UV2.x * 2.6);
	float t = TIME * 0.5;
	float h = flowing(p, speed, t);
	float e = 0.12;
	vec2 g = vec2(flowing(p + vec2(e, 0.0), speed, t) - h, flowing(p + vec2(0.0, e), speed, t) - h) / e;
	NORMAL = normalize(NORMAL + (TANGENT * g.x + BINORMAL * g.y) * -wave_strength * (1.0 + rush * 1.5));

	float streak = smoothstep(mix(0.72, 0.36, rush), mix(0.86, 0.66, rush), h);
	float edge = smoothstep(0.34, 0.02, mid) * smoothstep(0.35, 0.7, h) * foam_bank;
	float foam = clamp(streak * mix(0.10, 0.95, rush) + edge, 0.0, 1.0);
	float fres = pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), 4.0);

	ALBEDO = mix(mix(color_shallow, color_deep, deep), color_foam, foam);
	ALPHA = clamp(max(mix(alpha_shallow, alpha_deep, max(deep, fres)), foam), 0.0, 1.0) * smoothstep(-0.25, 0.12, mid);
	ROUGHNESS = mix(roughness, 0.7, foam);
	SPECULAR = specular;
}
