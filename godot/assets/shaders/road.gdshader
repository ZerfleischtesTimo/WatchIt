// Forstweg v2: saubere Flaechen (Erde, leicht dunklere Spuren, grasiger Mittelstreifen), weicher Rand.
shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_burley;

uniform vec4 c_dirt : source_color = vec4(0.58, 0.46, 0.33, 1.0);
uniform vec4 c_rut : source_color = vec4(0.48, 0.37, 0.26, 1.0);
uniform vec4 c_mid : source_color = vec4(0.52, 0.56, 0.32, 1.0);
uniform sampler2D soil_tex : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D soil_nrm : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D meadow_tex : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform vec3 mean_soil = vec3(0.2835, 0.1858, 0.1105);
uniform vec3 mean_meadow = vec3(0.4223, 0.4430, 0.1276);
uniform float soil_m = 3.0;
uniform float meadow_m = 2.6;
uniform float detail_fade_to_m = 190.0;
uniform float edge_fray = 0.55;       // Rand: Erde franst entlang der Halme aus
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
	float near = 1.0 - smoothstep(45.0, detail_fade_to_m, length(VERTEX));
	vec3 d_soil = mix(vec3(1.0), texture(soil_tex, wpos.xz / soil_m).rgb / mean_soil, near);
	vec3 d_grass = mix(vec3(1.0), texture(meadow_tex, wpos.xz / meadow_m).rgb / mean_meadow, near);
	float rut = smoothstep(0.03, 0.0, abs(vc.r - 0.026));     // Spur-Vertexfarbe (sehr dunkel)
	float mid = smoothstep(0.0, 0.012, vc.g - vc.r);           // gruenlicher Mittelstreifen
	vec3 col = mix(c_dirt.rgb, c_rut.rgb, rut);
	float mid_f = smoothstep(0.35, 0.65, mid + (d_grass.g - 1.0) * 0.5 * mid);
	col = mix(col * d_soil, c_mid.rgb * d_grass, mid_f);
	col *= 0.97 + 0.06 * texture(noise_tex, wpos.xz * 0.05).r;
	float n = texture(noise_tex, wpos.xz * puddle_freq + vec2(0.37, 0.11)).r + rut * puddle_rut;
	float puddle = smoothstep(puddle_cover, puddle_cover + 0.03, n) * (1.0 - mid) * smoothstep(puddle_from, 1.0, day_wet);
	col *= mix(1.0, wet_dark, day_wet);
	col = mix(col, mix(col * puddle_dark, day_haze.rgb * puddle_sky_level, puddle_sky), puddle);
	vec2 bump = (texture(soil_nrm, wpos.xz / soil_m).xy * 2.0 - 1.0) * near * (1.0 - mid_f);
	NORMAL = normalize(NORMAL + (VIEW_MATRIX * vec4(bump.x, 0.0, -bump.y, 0.0)).xyz * 0.9);
	NORMAL = normalize(mix(NORMAL, (VIEW_MATRIX * vec4(0.0, 1.0, 0.0, 0.0)).xyz, puddle));
	ALBEDO = col;
	ALPHA = smoothstep(0.25, 0.6, COLOR.a + (0.5 - texture(noise_tex, wpos.xz * 0.31).r - (d_grass.g - 1.0) * 0.6) * edge_fray * near);
	ROUGHNESS = mix(mix(0.97, wet_rough, day_wet), puddle_rough, puddle);
	SPECULAR = mix(0.1, wet_specular, day_wet);
}
