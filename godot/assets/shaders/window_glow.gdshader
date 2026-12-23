// Warmes Licht in Fensterscheiben (Build/BuildService.Hearth.cs): zweiter Durchgang ueber dem Glas, nur von aussen sichtbar.
// lit = +1 / -1: drinnen brennt Licht und aussen ist die lokale +Z- bzw. -Z-Seite; 0 = dunkel. glow = Helligkeit nach Uhrzeit und Wetter.
shader_type spatial;
render_mode blend_add, depth_draw_never, cull_disabled, unshaded, shadows_disabled, fog_disabled;

instance uniform float lit = 0.0;
uniform float glow = 0.0;
uniform vec3 color : source_color = vec3(1.0, 0.62, 0.28);
uniform float fade_m = 300.0;
uniform float room_m = 1.1;

varying vec3 local;
varying vec3 eye;

void vertex() {
	local = VERTEX;
	eye = (inverse(MODEL_MATRIX) * vec4(CAMERA_POSITION_WORLD, 1.0)).xyz;
}

void fragment() {
	vec3 ray = normalize(local - eye);
	float outside = smoothstep(0.02, 0.35, -ray.z * lit);
	// Blick ins Zimmer: unten im Raum heller (Lampe, Ofen), oben und zu den Seiten dunkler. Verschiebt sich mit dem Blickwinkel.
	vec2 room = local.xy + ray.xy / max(abs(ray.z), 0.2) * room_m;
	float pool = exp(-dot(room - vec2(0.0, 1.2), room - vec2(0.0, 1.2)) * 0.55);
	float far = exp(-length(VERTEX) / fade_m);
	ALBEDO = color * glow * outside * abs(lit) * (0.30 + 0.95 * pool) * far;
	ALPHA = 1.0;
}
