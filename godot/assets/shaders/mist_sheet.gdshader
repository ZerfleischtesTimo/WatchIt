// Bodennebel (Ambience.cs): grosse, weiche Schwaden, die sich zur Kamera drehen und ueber Wiese und Wald ziehen.
// Weicher Rand zu allem, was sie schneiden (Tiefenbild), nahe an der Kamera durchsichtig. INSTANCE_CUSTOM.x = Zufall je Schwade.
shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never, shadows_disabled, fog_disabled;

uniform sampler2D noise_tex : filter_linear_mipmap, repeat_enable;
uniform sampler2D depth_tex : hint_depth_texture, filter_linear, repeat_disable;
uniform float amount = 0.0;       // 0 = kein Nebel (setzt Ambience.cs nach Uhrzeit und Wetter)
uniform float opacity = 0.35;
uniform float drift_mps = 0.35;
uniform vec2 wind_dir = vec2(1.0, 0.0);
uniform float wander_m = 14.0;
uniform float soft_m = 2.5;
uniform float near_m = 4.0;
uniform float far_m = 90.0;
uniform vec3 tint : source_color = vec3(1.0);
global uniform vec4 day_haze : source_color;

varying float v_seed;

void vertex() {
	v_seed = INSTANCE_CUSTOM.x;
	vec3 c = MODEL_MATRIX[3].xyz;
	float s = fract(TIME * drift_mps / wander_m + v_seed) - 0.5;
	c.xz += wind_dir * s * wander_m;
	vec3 to_cam = CAMERA_POSITION_WORLD - c;
	vec3 right = normalize(vec3(to_cam.z, 0.0, -to_cam.x));
	vec2 size = vec2(length(MODEL_MATRIX[0].xyz), length(MODEL_MATRIX[1].xyz));
	vec3 world = c + right * VERTEX.x * size.x + vec3(0.0, VERTEX.y * size.y, 0.0);
	VERTEX = (inverse(MODEL_MATRIX) * vec4(world, 1.0)).xyz;
	// Zu nah oder zu fern: gar nicht zeichnen (spart Fuellrate)
	float away = length(to_cam);
	if (away < near_m || away > far_m) VERTEX = vec3(0.0);
	// Ein- und Ausblenden am Anfang und Ende des Weges, damit nichts springt
	COLOR.a = smoothstep(0.5, 0.25, abs(s));
}

void fragment() {
	vec2 p = UV * 2.0 - 1.0;
	float shape = smoothstep(1.0, 0.1, length(p * vec2(1.0, 1.0 + 0.6 * step(0.0, -p.y))));
	float n = texture(noise_tex, UV * vec2(0.55, 0.22) + vec2(v_seed * 7.3 - TIME * 0.006, v_seed * 3.1)).r;
	n = smoothstep(0.30, 0.72, n);
	float raw = texture(depth_tex, SCREEN_UV).r;
	vec4 v = INV_PROJECTION_MATRIX * vec4(SCREEN_UV * 2.0 - 1.0, raw, 1.0);
	float behind = -v.z / v.w + VERTEX.z;
	float dist = length(VERTEX);
	float fade = clamp(behind / soft_m, 0.0, 1.0) * smoothstep(near_m, near_m * 2.5, dist) * (1.0 - smoothstep(far_m * 0.6, far_m, dist));
	ALBEDO = day_haze.rgb * tint;
	ALPHA = shape * n * fade * opacity * amount * COLOR.a;
}
