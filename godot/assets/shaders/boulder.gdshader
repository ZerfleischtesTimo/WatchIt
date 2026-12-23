// Findlinge und Bachsteine: Fels und Moos dreiachsig projiziert (keine UV-Naehte je Dreieck). Moos waechst auf dem, was nach oben zeigt,
// und laeuft ueber das Relief der Textur aus; Regen dunkelt und glaettet. Materialien schreibt tools/textures/gen_materials.py.
shader_type spatial;
render_mode diffuse_burley;

global uniform float day_wet;
uniform sampler2D rock_albedo : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D rock_normal : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D moss_albedo : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform vec3 rock_color : source_color = vec3(0.45);
uniform vec3 dark_color : source_color = vec3(0.34);
uniform vec3 moss_color : source_color = vec3(0.37, 0.5, 0.2);
uniform float moss : hint_range(0.0, 1.0) = 0.5;
uniform float rock_tile_m = 1.0;
uniform float moss_tile_m = 0.6;
uniform float normal_strength = 1.0;
uniform float roughness = 0.95;
uniform vec3 lichen_color : source_color = vec3(0.60, 0.62, 0.50);
uniform vec3 lichen_rust : source_color = vec3(0.62, 0.40, 0.17);
uniform float lichen : hint_range(0.0, 1.0) = 0.8;
uniform float rock_gain = 1.3;
uniform float wet_dark = 0.68;
uniform float wet_rough = 0.38;

varying vec3 opos;
varying vec3 onormal;
varying float up;
varying vec3 ax;
varying vec3 ay;
varying vec3 az;

float hash3(vec3 p) {
	p = fract(p * vec3(0.1031, 0.1030, 0.0973));
	p += dot(p, p.yxz + 33.33);
	return fract((p.x + p.y) * p.z);
}

float noise3(vec3 p) {
	vec3 i = floor(p), f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(mix(hash3(i), hash3(i + vec3(1, 0, 0)), f.x), mix(hash3(i + vec3(0, 1, 0)), hash3(i + vec3(1, 1, 0)), f.x), f.y),
			mix(mix(hash3(i + vec3(0, 0, 1)), hash3(i + vec3(1, 0, 1)), f.x), mix(hash3(i + vec3(0, 1, 1)), hash3(i + vec3(1, 1, 1)), f.x), f.y), f.z);
}

void vertex() {
	float scale = length(MODEL_MATRIX[0].xyz);
	opos = VERTEX * scale + MODEL_MATRIX[3].xyz * 0.37;            // jeder Stein hat einen anderen Ausschnitt
	onormal = NORMAL;
	up = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz).y;
	ax = normalize((MODELVIEW_MATRIX * vec4(1.0, 0.0, 0.0, 0.0)).xyz);
	ay = normalize((MODELVIEW_MATRIX * vec4(0.0, 1.0, 0.0, 0.0)).xyz);
	az = normalize((MODELVIEW_MATRIX * vec4(0.0, 0.0, 1.0, 0.0)).xyz);
}

void fragment() {
	vec3 n = normalize(onormal);
	vec3 w = pow(abs(n), vec3(5.0));
	w /= w.x + w.y + w.z;
	vec3 p = opos / rock_tile_m;
	vec3 rock = texture(rock_albedo, p.zy).rgb * w.x + texture(rock_albedo, p.xz).rgb * w.y + texture(rock_albedo, p.xy).rgb * w.z;
	vec2 tx = texture(rock_normal, p.zy).xy * 2.0 - 1.0;
	vec2 ty = texture(rock_normal, p.xz).xy * 2.0 - 1.0;
	vec2 tz = texture(rock_normal, p.xy).xy * 2.0 - 1.0;
	vec3 bump = vec3(0.0, -tx.y, tx.x) * w.x + vec3(ty.x, 0.0, -ty.y) * w.y + vec3(tz.x, -tz.y, 0.0) * w.z;

	float big = noise3(opos * 1.7 + 11.0);
	float fine = noise3(opos * 7.0);
	float relief = dot(rock, vec3(0.33));
	vec3 col = rock * rock_gain * mix(dark_color, rock_color, smoothstep(0.25, 0.6, big * 0.75 + fine * 0.25));
	float rough = roughness;

	// Rostige Schlieren und Flechten: runde, am Rand zerfranste Flecken auf Flaechen, die Licht bekommen.
	float cell = noise3(opos * 4.3 + 31.0) * 0.62 + noise3(opos * 13.0 + 5.0) * 0.26 + noise3(opos * 31.0) * 0.12;
	float open = smoothstep(-0.25, 0.35, up);
	float pale = smoothstep(0.535, 0.565, cell + (big - 0.5) * 0.18) * open * lichen;
	float cell2 = noise3(opos * 5.7 - 17.0) * 0.66 + noise3(opos * 19.0 - 3.0) * 0.34;
	float rust = smoothstep(0.70, 0.735, cell2) * open * lichen;
	col = mix(col, lichen_color * (0.62 + 0.75 * relief), pale * 0.80);
	col = mix(col, lichen_rust * (0.55 + 0.8 * relief), rust * 0.55);

	// Moos: Lage nach oben, grosse Flecken, Rand vom Relief zerfranst.
	float grow = up * 0.95 + (big - 0.5) * 1.1 + (fine - 0.5) * 0.45 + (0.55 - relief) * 0.5 + (moss - 0.5) * 0.9;
	float m = smoothstep(0.62, 0.86, grow) * step(0.01, moss);
	if (m > 0.0) {
		vec3 q = opos / moss_tile_m;
		vec3 green = texture(moss_albedo, q.zy).rgb * w.x + texture(moss_albedo, q.xz).rgb * w.y + texture(moss_albedo, q.xy).rgb * w.z;
		float pad = noise3(opos * 16.0 + 3.0) * 0.65 + noise3(opos * 41.0) * 0.35;      // Polster: Kuppen hell, Mulden dunkel
		green *= moss_color * mix(0.72, 1.15, fine) * mix(0.55, 1.25, smoothstep(0.25, 0.7, pad)) * mix(vec3(1.12, 1.0, 0.8), vec3(0.88, 1.0, 1.0), big);
		col = mix(col, green, m);
		rough = mix(rough, 1.0, m);
	}
	col *= mix(1.0, wet_dark, day_wet);
	ALBEDO = col * COLOR.rgb;
	ROUGHNESS = mix(rough, mix(wet_rough, 0.8, m), day_wet);
	SPECULAR = mix(0.2, 0.45, day_wet * (1.0 - m));
	vec3 on = normalize(n + bump * normal_strength * (1.0 - m * 0.55));
	NORMAL = normalize(ax * on.x + ay * on.y + az * on.z);
}
