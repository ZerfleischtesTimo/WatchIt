// Ferne Bergketten als gestaffelte Silhouetten. Kein Licht, kein Engine-Dunst: die Farbe kommt aus
// Kettenfarbe und Horizontfarbe (DayLight), hinten heller, am Fuss im Talnebel.
shader_type spatial;
render_mode unshaded, fog_disabled, cull_disabled, shadows_disabled;

uniform vec3 ridge_color : source_color = vec3(0.5, 0.42, 0.5);
uniform vec3 horizon_color : source_color = vec3(0.98, 0.76, 0.58);
uniform float foot_haze = 0.3;

void fragment() {
	// COLOR.r = Dunstanteil der Kette, UV.y = 0 am Fuss, 1 am Grat
	float haze = clamp(COLOR.r + (1.0 - UV.y) * foot_haze, 0.0, 1.0);
	ALBEDO = mix(ridge_color, horizon_color, haze);
}
