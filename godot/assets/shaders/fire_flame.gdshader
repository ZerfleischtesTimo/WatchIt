shader_type spatial;
// Flammenzunge (Lagerfeuer, Feuerschale, Kamin, Grill): eine Karte, die sich zur Kamera dreht. Form = Tropfen, dessen Rand ein
// nach oben laufendes Rauschen zerfranst; die Hitze faellt vom gelben Kern unten zur roten Spitze. Unbeleuchtet, damit sie
// nachts von selbst leuchtet (Glow im Environment). Werte setzt Camp.cs aus tuning.json → camp.
render_mode unshaded, cull_disabled, shadows_disabled, blend_mix, depth_draw_never, fog_disabled;

uniform vec3 color_core : source_color = vec3(1.0, 0.74, 0.26);
uniform vec3 color_mid : source_color = vec3(1.0, 0.36, 0.05);
uniform vec3 color_tip : source_color = vec3(0.72, 0.09, 0.015);
uniform float energy = 1.7;
uniform float sway_m = 0.05;
uniform float speed = 3.0;
uniform float stretch = 0.18;
uniform float burn = 1.0;          // 0 = aus, 1 = brennt voll
uniform float lean_to_view = 0.35; // so weit kippt die Karte mit, wenn man von oben schaut
instance uniform float phase = 0.0;

float hash(vec2 p) {
	p = fract(p * vec2(123.34, 456.21));
	p += dot(p, p + 45.32);
	return fract(p.x * p.y);
}

float noise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), f.x), mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), f.x), f.y);
}

void vertex() {
	// VERTEX: x = seitlich, y = Hoehe in Metern; UV.y = Hoehe 0 (Fuss) bis 1 (Spitze)
	float t = TIME * speed + phase;
	float h = UV.y;
	float grow = burn * (1.0 + stretch * sin(t * 1.9));
	vec3 origin = MODEL_MATRIX[3].xyz;
	float size = length(MODEL_MATRIX[1].xyz);
	vec3 right = normalize(cross(vec3(0.0, 1.0, 0.0), INV_VIEW_MATRIX[2].xyz) + vec3(1e-5, 0.0, 0.0));
	vec3 up = normalize(mix(vec3(0.0, 1.0, 0.0), INV_VIEW_MATRIX[1].xyz, lean_to_view));
	float side = VERTEX.x * mix(0.3, 1.0, burn) + (sin(t * 1.3 + h * 3.5) + 0.5 * sin(t * 2.9 + phase)) * sway_m * h * h;
	VERTEX = (inverse(MODEL_MATRIX) * vec4(origin + (right * side + up * VERTEX.y * grow) * size, 1.0)).xyz;
}

void fragment() {
	float h = UV.y;
	float x = UV.x * 2.0 - 1.0;
	float t = TIME * speed;
	float big = noise(vec2(x * 1.3 + phase * 7.1, h * 2.2 - t * 0.55 + phase * 3.0));
	float fine = noise(vec2(x * 3.6 - phase * 5.3, h * 4.6 - t * 1.05 + phase));
	x += (big - 0.5) * 1.1 * h;
	// Tropfen: schnell breit, dann langsam spitz
	float width = 0.74 * sqrt(smoothstep(0.0, 0.26, h)) * pow(max(1.0 - h, 0.0), 0.72);
	float body = width - abs(x) - (fine * 0.42 + big * 0.20) * smoothstep(0.05, 0.9, h);
	float alpha = smoothstep(0.0, 0.11, body) * smoothstep(0.0, 0.07, h);
	float heat = clamp(body * 2.3 + 0.16 - h * 0.38 + (fine - 0.5) * 0.18, 0.0, 1.0);
	vec3 c = mix(color_tip, color_mid, smoothstep(0.02, 0.30, heat));
	c = mix(c, color_core, smoothstep(0.42, 0.88, heat));
	ALBEDO = c * energy * mix(0.75, 1.25, heat);
	ALPHA = alpha * mix(0.72, 0.96, heat) * smoothstep(0.0, 0.25, burn);
}
