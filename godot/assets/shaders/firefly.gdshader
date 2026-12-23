// Gluehwuermchen (Ambience.cs): ein kleines Leuchtkorn je Tier, zur Kamera gedreht. Bahn und Blinken nur im Vertex-Shader.
// INSTANCE_CUSTOM = (Zufall, Zufall, Radius, Hoehe). VERTEX = Quad mit Kantenlaenge 1.
shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled, fog_disabled;

uniform float amount = 0.0;
uniform float size_m = 0.26;
uniform float min_angle = 0.0085; // kleinste sichtbare Groesse (Meter je Meter Abstand), sonst flimmern ferne Punkte
uniform float fly_speed = 0.35;
uniform float blink_s = 3.4;
uniform float energy = 2.2;
uniform float far_m = 60.0;
uniform vec3 color : source_color = vec3(0.86, 1.0, 0.42);

varying float v_glow;

void vertex() {
	float a = INSTANCE_CUSTOM.x * 6.2832;
	float b = INSTANCE_CUSTOM.y;
	float t = TIME * fly_speed * (0.6 + b * 0.8) + a * 3.0;
	float r = INSTANCE_CUSTOM.z;
	vec3 path = vec3(sin(t) + 0.45 * sin(t * 2.7 + a), 0.0, cos(t * 0.77 + a) + 0.45 * cos(t * 2.1)) * r;
	path.y = INSTANCE_CUSTOM.w * (0.55 + 0.35 * sin(t * 1.3 + a) + 0.10 * sin(t * 4.1));
	vec3 at = (MODEL_MATRIX * vec4(path, 1.0)).xyz;
	float d = distance(at, CAMERA_POSITION_WORLD);
	// Weich an, kurz halten, langsam aus; jedes Tier mit eigenem Takt
	float p = fract(TIME / (blink_s * (0.7 + 0.7 * b)) + INSTANCE_CUSTOM.x * 7.0);
	float blink = smoothstep(0.0, 0.10, p) * (1.0 - smoothstep(0.32, 0.72, p));
	float s = size_m * (0.8 + 0.4 * b);
	float shown = max(s, d * min_angle);
	v_glow = blink * smoothstep(0.0, 0.15, amount - b * 0.85) * (1.0 - smoothstep(far_m * 0.7, far_m, d)) * smoothstep(0.4, 1.2, d);
	v_glow *= mix(1.0, s / shown, 0.5);
	vec3 q = at + (INV_VIEW_MATRIX[0].xyz * VERTEX.x + INV_VIEW_MATRIX[1].xyz * VERTEX.y) * (v_glow > 0.002 ? shown : 0.0);
	VERTEX = (inverse(MODEL_MATRIX) * vec4(q, 1.0)).xyz;
}

void fragment() {
	float r = length(UV - 0.5) * 2.0;
	float halo = pow(max(1.0 - r, 0.0), 2.2) * 0.42;
	float core = 1.0 - smoothstep(0.04, 0.16, r);
	ALBEDO = mix(color, vec3(1.0, 1.0, 0.85), core * 0.6) * (halo + core) * v_glow * energy;
}
