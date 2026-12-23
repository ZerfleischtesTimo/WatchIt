// Rauchsaeule als deterministischer "Ballen-Foerderband": jeder Ballen steigt in Schleife auf (kein Partikel-Vorlauf noetig).
// INSTANCE_CUSTOM.x = Zufall, .y = Phasen-Offset. Billboard in Weltkoordinaten, Wind-Drift, Ausfransen oben.
shader_type spatial;
render_mode blend_mix, depth_draw_never, cull_disabled, unshaded, shadows_disabled, skip_vertex_transform, fog_disabled;

uniform sampler2D puff : source_color, filter_linear_mipmap;
uniform float height = 90.0;
uniform float base_size = 8.0;
uniform float top_size = 45.0;
uniform vec3 wind = vec3(28.0, 0.0, 8.0);
uniform float wobble = 1.5;
uniform float speed = 0.018;
uniform vec4 col_base : source_color = vec4(0.50, 0.48, 0.46, 1.0);
uniform vec4 col_top : source_color = vec4(0.88, 0.86, 0.83, 1.0);
uniform vec4 col_sunlit : source_color = vec4(1.0, 0.86, 0.72, 1.0);
// Tageslicht kommt global aus DayLight (project.godot [shader_globals]); im Menue gelten die Abend-Vorgaben.
global uniform vec4 day_tint : source_color;
global uniform vec4 day_haze : source_color;
global uniform vec3 day_sun_dir;
uniform float opacity = 0.8;
uniform float glow = 0.0;
uniform float haze_max = 0.4;
uniform float haze_dist = 3500.0;

varying float vt;
varying float vr;
varying float vside;

void vertex() {
	float r = INSTANCE_CUSTOM.x;
	float t = fract(TIME * speed + INSTANCE_CUSTOM.y);
	vt = t; vr = r;
	float wob = wobble + t * height * 0.07;
	vec3 center = vec3(0.0, t * height, 0.0) + wind * pow(t, 1.6)
		+ vec3(sin(r * 40.0 + TIME * 0.21), 0.0, cos(r * 31.0 + TIME * 0.17)) * wob;
	float size = mix(base_size, top_size, pow(t, 0.75)) * (0.7 + 0.6 * r);
	vec3 right = normalize(INV_VIEW_MATRIX[0].xyz);
	vec3 up = normalize(INV_VIEW_MATRIX[1].xyz);
	float a = r * 6.2831 + TIME * 0.04 * (r - 0.5);
	vec2 v = vec2(VERTEX.x * cos(a) - VERTEX.y * sin(a), VERTEX.x * sin(a) + VERTEX.y * cos(a));
	vec3 world = (MODEL_MATRIX * vec4(center, 1.0)).xyz + (right * v.x + up * v.y) * size;
	vside = dot(normalize(right * v.x + up * v.y), normalize(day_sun_dir)) * 0.5 + 0.5;
	VERTEX = (VIEW_MATRIX * vec4(world, 1.0)).xyz;
}

void fragment() {
	vec4 tex = texture(puff, UV);
	vec3 c = mix(col_base.rgb, col_top.rgb, smoothstep(0.0, 0.7, vt));
	c = mix(c, c * col_sunlit.rgb * 1.15, vside * 0.6) * tex.rgb * day_tint.rgb;
	c += vec3(1.0, 0.42, 0.12) * glow * (1.0 - smoothstep(0.0, 0.12, vt)) * 1.5;
	float d = length(VERTEX);
	c = mix(c, day_haze.rgb, clamp(d / haze_dist, 0.0, 1.0) * haze_max);
	ALBEDO = c;
	float fade = smoothstep(0.0, 0.06, vt) * (1.0 - smoothstep(0.55, 1.0, vt));
	ALPHA = clamp(tex.a * opacity * fade * (0.7 + 0.3 * vr), 0.0, 1.0);
}
