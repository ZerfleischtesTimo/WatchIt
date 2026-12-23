// Stilles Wasser in Gefaessen (Badezuber, Regentonne, Vogeltraenke): runde Scheibe mit kleinen, wandernden Wellen und dunklem Rand am Gefaess.
shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, shadows_disabled;

uniform vec4 color : source_color = vec4(0.12, 0.24, 0.24, 1.0);
uniform float alpha = 0.8;
uniform float ripple = 0.05;
uniform float radius = 0.8;

varying vec2 place;
varying vec2 world_place;

void vertex() {
	place = VERTEX.xz;
	world_place = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xz;
}

// Steigung einer kleinen Welle in Richtung d
vec2 wave(vec2 p, vec2 d, float len, float speed) {
	return d * cos(dot(p, d) * TAU / len + TIME * speed);
}

void fragment() {
	float r = length(place) / radius;
	if (r > 1.0) discard;
	vec2 slope = wave(world_place, vec2(0.80, 0.60), 0.31, 1.7) + wave(world_place, vec2(-0.45, 0.89), 0.19, 2.3) * 0.7
		+ wave(world_place, vec2(0.98, -0.20), 0.13, 3.1) * 0.5 + place / max(length(place), 0.01) * cos(r * 19.0 - TIME * 2.1) * 0.5;
	NORMAL = normalize((VIEW_MATRIX * vec4(normalize(vec3(-slope.x * ripple, 1.0, -slope.y * ripple)), 0.0)).xyz);
	float edge = smoothstep(0.80, 1.0, r);
	ALBEDO = color.rgb * mix(1.0, 0.55, edge);
	ROUGHNESS = 0.06;
	SPECULAR = 0.6;
	float facing = pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), 3.0);
	ALPHA = mix(alpha, 1.0, max(facing, edge * 0.6));
}
