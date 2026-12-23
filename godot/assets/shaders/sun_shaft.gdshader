// Sonnenstrahl durch ein Fenster (Build/BuildService.Daylight.cs). Lokal: Ursprung = Mitte der Scheibe, +Z = ins Zimmer.
// Gezeichnet wird das schraege Prisma von der Scheibe entlang der Sonne; wie viel davon der Blick durchquert, folgt aus der Geometrie
// (weiche Raender ohne Schichten). Die Raumgrenzen schneiden ab, was hinter Seitenwand oder Boden laege.
shader_type spatial;
render_mode blend_add, unshaded, cull_front, depth_draw_never, depth_test_disabled, shadows_disabled, fog_disabled;

global uniform vec3 day_sun_dir;

uniform sampler2D depth_tex : hint_depth_texture, repeat_disable, filter_nearest;
uniform vec3 color : source_color = vec3(1.0, 0.85, 0.6);
uniform float strength = 0.0;   // nach Uhrzeit und Wetter
uniform float density = 0.5;    // je Meter Weg durch den Strahl
uniform float forward = 1.2;    // heller beim Blick gegen die Sonne
uniform float bar_m = 0.03;     // Schatten der Sprossen
uniform float fade = 0.75;      // so viel schwaecher am Ende
uniform float visible_m = 30.0;

instance uniform vec2 half_m = vec2(0.45, 0.6);
instance uniform vec3 room_min = vec3(-2.0, -1.5, 0.0);
instance uniform vec3 room_max = vec3(2.0, 1.0, 3.0);

varying vec3 v_pos;
varying vec3 v_eye;
varying vec3 v_slope;   // xy = Versatz je Meter ins Zimmer, z = Laenge entlang Z
varying float v_face;

void vertex() {
	vec3 d = -normalize(day_sun_dir) * mat3(MODEL_MATRIX);
	float inward = max(d.z, 0.05);
	vec2 slope = d.xy / inward;
	float len = min(room_max.z, (half_m.y - room_min.y) / max(-slope.y, 0.001));
	v_slope = vec3(slope, len);
	v_face = smoothstep(0.10, 0.40, d.z);
	float z = (VERTEX.z + 0.5) * len;
	VERTEX = vec3(VERTEX.xy * 2.0 * half_m + slope * z, z) * step(0.001, v_face * strength);
	v_pos = VERTEX;
	v_eye = (inverse(MODEL_MATRIX) * vec4(CAMERA_POSITION_WORLD, 1.0)).xyz;
}

void slab(float o, float r, float lo, float hi, inout float t0, inout float t1) {
	float inv = 1.0 / (abs(r) < 1e-5 ? 1e-5 : r);
	float a = (lo - o) * inv;
	float b = (hi - o) * inv;
	t0 = max(t0, min(a, b));
	t1 = min(t1, max(a, b));
}

void fragment() {
	vec4 view = INV_PROJECTION_MATRIX * vec4(SCREEN_UV * 2.0 - 1.0, texture(depth_tex, SCREEN_UV).x, 1.0);
	vec3 ray = normalize(v_pos - v_eye);
	float t0 = 0.0;
	float t1 = length(view.xyz / view.w);
	vec2 o = v_eye.xy - v_slope.xy * v_eye.z;
	vec2 r = ray.xy - v_slope.xy * ray.z;
	slab(o.x, r.x, -half_m.x, half_m.x, t0, t1);
	slab(o.y, r.y, -half_m.y, half_m.y, t0, t1);
	slab(v_eye.z, ray.z, 0.0, v_slope.z, t0, t1);
	slab(v_eye.x, ray.x, room_min.x, room_max.x, t0, t1);
	slab(v_eye.y, ray.y, room_min.y, room_max.y, t0, t1);
	float way = max(t1 - t0, 0.0);
	float mid = 0.5 * (t0 + t1);
	vec2 at = o + r * mid;
	float along = clamp((v_eye.z + ray.z * mid) / v_slope.z, 0.0, 1.0);
	vec2 rim = smoothstep(vec2(0.0), vec2(0.10), half_m - abs(at));
	vec2 bar = 1.0 - 0.55 * exp(-at * at / (bar_m * bar_m));
	// Schlieren laengs des Strahls, langsam wandernd (Staub)
	float dust = 0.82 + 0.18 * sin(at.x * 23.0 + sin(at.y * 9.0 + TIME * 0.21) * 2.0 + TIME * 0.13) * sin(at.y * 17.0 - TIME * 0.17);
	vec3 sun = normalize(vec3(-v_slope.xy, -1.0));
	float glare = 1.0 + forward * pow(max(dot(ray, sun), 0.0), 3.0);
	float amount = (1.0 - exp(-way * density)) * (1.0 - fade * along) * rim.x * rim.y * bar.x * bar.y * dust * glare;
	ALBEDO = color * strength * v_face * amount * (1.0 - smoothstep(visible_m * 0.7, visible_m, length(v_eye)));
	ALPHA = 1.0;
}
