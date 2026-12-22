// Schmetterlinge (Ambience.cs): zwei Fluegel je Tier, Flug und Fluegelschlag nur im Vertex-Shader.
// INSTANCE_CUSTOM = (Zufall, Zufall, Radius, Hoehe). VERTEX.x = Spannweite, Koerper bei x = 0.
shader_type spatial;
render_mode cull_disabled;

uniform float amount = 0.0;
uniform float flap_speed = 15.0;
uniform float fly_speed = 0.55;

varying vec3 v_col;
varying vec2 v_uv;

void vertex() {
	float a = INSTANCE_CUSTOM.x * 6.2832;
	float t = TIME * fly_speed * (0.7 + INSTANCE_CUSTOM.y * 0.6) + a;
	float r = INSTANCE_CUSTOM.z;
	vec3 path = vec3(sin(t) + 0.5 * sin(t * 2.3 + a), 0.0, cos(t * 0.8 + a) + 0.5 * cos(t * 1.9)) * r;
	path.y = INSTANCE_CUSTOM.w * (0.5 + 0.35 * sin(t * 1.7 + a) + 0.08 * sin(t * 9.0));
	vec2 dir = normalize(vec2(cos(t) + 1.15 * cos(t * 2.3 + a), -0.8 * sin(t * 0.8 + a) - 0.95 * sin(t * 1.9)) + vec2(1e-4));
	// Segeln und Flattern wechseln sich ab
	float flap = sin(TIME * flap_speed + a * 5.0) * smoothstep(-0.7, 0.1, sin(t * 3.1)) * 0.95 + 0.30;
	vec3 p = VERTEX;
	p.y += abs(p.x) * sin(flap);
	p.x *= cos(flap);
	p *= smoothstep(0.0, 0.2, amount - INSTANCE_CUSTOM.y * 0.8);
	vec3 q = vec3(p.x * -dir.y + p.z * dir.x, p.y, p.x * dir.x + p.z * dir.y);
	VERTEX = q + path;
	NORMAL = vec3(0.0, 1.0, 0.0);
	v_col = COLOR.rgb;
	v_uv = UV;
}

void fragment() {
	// Dunkler Fluegelrand und Koerper
	float edge = smoothstep(0.78, 0.92, v_uv.x) + smoothstep(0.10, 0.04, v_uv.x);
	ALBEDO = mix(v_col, vec3(0.05, 0.04, 0.04), clamp(edge, 0.0, 1.0));
	ROUGHNESS = 1.0;
	SPECULAR = 0.0;
	BACKLIGHT = v_col * 0.4;
}
