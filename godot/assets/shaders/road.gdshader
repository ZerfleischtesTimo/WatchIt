// Forstweg v2: saubere Flaechen (Erde, leicht dunklere Spuren, grasiger Mittelstreifen), weicher Rand.
shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_burley;

uniform vec4 c_dirt : source_color = vec4(0.58, 0.46, 0.33, 1.0);
uniform vec4 c_rut : source_color = vec4(0.48, 0.37, 0.26, 1.0);
uniform vec4 c_mid : source_color = vec4(0.52, 0.56, 0.32, 1.0);
uniform sampler2D noise_tex : filter_linear_mipmap, repeat_enable;
// Naesse (global day_wet aus dem Wetter): dunkler, glatter, Pfuetzen in den Spuren.
global uniform float day_wet;
global uniform vec4 day_haze : source_color;   // Dunstfarbe (bei Regen grau): spiegelt sich in den Pfuetzen
uniform float puddle_sky = 0.4;       // Anteil Himmel im Pfuetzen-Ton
uniform float puddle_sky_level = 0.55; // Helligkeit des gespiegelten Himmels
uniform float wet_dark = 0.62;
uniform float wet_rough = 0.45;
uniform float wet_specular = 0.35;
uniform float puddle_freq = 0.05;     // Rauschen je Meter fuer die Pfuetzen
uniform float puddle_cover = 0.7;    // Rauschwert, ab dem es Pfuetze wird (groesser = weniger)
uniform float puddle_rut = 0.12;      // in den Spuren kommen sie frueher
uniform float puddle_from = 0.55;     // ab dieser Naesse
uniform float puddle_dark = 0.5;
uniform float puddle_rough = 0.03;

varying vec3 wpos;
void vertex() { wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz; }

void fragment() {
	// COLOR.r: 0 = Rand, COLOR.g kodiert Zone (wird aus der Vertexfarbe abgeleitet): dunkel = Spur, gruen = Mitte
	vec3 vc = pow(COLOR.rgb, vec3(2.2));
	float rut = smoothstep(0.03, 0.0, abs(vc.r - 0.026));     // Spur-Vertexfarbe (sehr dunkel)
	float mid = smoothstep(0.0, 0.012, vc.g - vc.r);           // gruenlicher Mittelstreifen
	vec3 col = mix(c_dirt.rgb, c_rut.rgb, rut);
	col = mix(col, c_mid.rgb, mid);
	col *= 0.97 + 0.06 * texture(noise_tex, wpos.xz * 0.05).r;
	float n = texture(noise_tex, wpos.xz * puddle_freq + vec2(0.37, 0.11)).r + rut * puddle_rut;
	float puddle = smoothstep(puddle_cover, puddle_cover + 0.03, n) * (1.0 - mid) * smoothstep(puddle_from, 1.0, day_wet);
	col *= mix(1.0, wet_dark, day_wet);
	col = mix(col, mix(col * puddle_dark, day_haze.rgb * puddle_sky_level, puddle_sky), puddle);
	NORMAL = normalize(mix(NORMAL, (VIEW_MATRIX * vec4(0.0, 1.0, 0.0, 0.0)).xyz, puddle));
	ALBEDO = col;
	ALPHA = smoothstep(0.0, 0.6, COLOR.a);
	ROUGHNESS = mix(mix(0.97, wet_rough, day_wet), puddle_rough, puddle);
	SPECULAR = mix(0.1, wet_specular, day_wet);
}
