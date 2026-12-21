// Schwebeteilchen (Pollen, Staub) im Gegenlicht (LeafFall.cs): weicher, unbeleuchteter Punkt, immer zur Kamera gedreht.
// Leuchtet staerker, wenn man gegen die Sonne schaut, und folgt dem Tageslicht (nachts fast unsichtbar).
shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, cull_disabled, shadows_disabled;

global uniform vec4 day_tint : source_color;
global uniform vec3 day_sun_dir;

uniform vec4 tint : source_color = vec4(1.0, 0.93, 0.74, 1.0);
uniform float opacity = 0.35;        // Grundhelligkeit
uniform float sun_boost = 2.5;       // Zuschlag beim Blick gegen die Sonne
uniform float sun_power = 3.0;
uniform float drift_m = 0.12;        // langsames Schweben um die Bahn
uniform float near_fade_m = 0.8;     // direkt vor der Kamera ausblenden

varying float v_alpha;

void vertex() {
	float r = fract(sin(float(INSTANCE_ID) * 78.233) * 43758.5453);
	float phase = INSTANCE_CUSTOM.y;
	vec3 origin = MODEL_MATRIX[3].xyz;
	origin += vec3(sin(TIME * 0.7 + r * 30.0), sin(TIME * 0.5 + r * 17.0), cos(TIME * 0.6 + r * 23.0)) * drift_m;
	vec3 to_mote = origin - CAMERA_POSITION_WORLD;
	float dist = length(to_mote);
	float glare = pow(max(dot(to_mote / max(dist, 0.001), normalize(day_sun_dir)), 0.0), sun_power);
	float life = smoothstep(0.0, 0.2, phase) * (1.0 - smoothstep(0.75, 1.0, phase));
	float twinkle = 0.75 + 0.25 * sin(TIME * (1.5 + r * 2.0) + r * 50.0);
	float day = dot(day_tint.rgb, vec3(0.3333));
	v_alpha = opacity * (1.0 + glare * sun_boost) * life * twinkle * day * smoothstep(near_fade_m * 0.5, near_fade_m, dist);
	// Zur Kamera drehen (Billboard), Lage aus dem Teilchen.
	mat4 facing = mat4(INV_VIEW_MATRIX[0], INV_VIEW_MATRIX[1], INV_VIEW_MATRIX[2], vec4(origin, 1.0));
	MODELVIEW_MATRIX = VIEW_MATRIX * facing;
	MODELVIEW_NORMAL_MATRIX = mat3(MODELVIEW_MATRIX);
}

void fragment() {
	float d = length(UV - vec2(0.5)) * 2.0;
	float soft = 1.0 - smoothstep(0.0, 1.0, d);
	ALBEDO = tint.rgb;
	ALPHA = clamp(soft * soft * v_alpha, 0.0, 1.0);
}
