// Wand, die innen und aussen verschieden gestrichen ist (PaintKit.cs): vorne (+Z des Modells = aussen) gilt Satz A, hinten Satz B.
// Sonst wie die Oberflaechen-Materialien aus tools/textures/gen_materials.py (Textur mal Farbe mal gebackene Verschattung).
shader_type spatial;

uniform sampler2D albedo_a : source_color, repeat_enable, filter_linear_mipmap_anisotropic;
uniform sampler2D normal_a : hint_normal, repeat_enable, filter_linear_mipmap_anisotropic;
uniform sampler2D orm_a : repeat_enable, filter_linear_mipmap_anisotropic;
uniform vec4 color_a : source_color = vec4(1.0);
uniform vec3 surface_a = vec3(0.8, 0.8, 0.0); // Rauheit, Staerke der Normalen, Metall
uniform sampler2D albedo_b : source_color, repeat_enable, filter_linear_mipmap_anisotropic;
uniform sampler2D normal_b : hint_normal, repeat_enable, filter_linear_mipmap_anisotropic;
uniform sampler2D orm_b : repeat_enable, filter_linear_mipmap_anisotropic;
uniform vec4 color_b : source_color = vec4(1.0);
uniform vec3 surface_b = vec3(0.8, 0.8, 0.0);
uniform float ao_light = 0.25;

varying float v_side;

void vertex() {
	v_side = VERTEX.z;
}

void fragment() {
	bool front = v_side > 0.0;
	vec3 tex = front ? texture(albedo_a, UV).rgb * color_a.rgb : texture(albedo_b, UV).rgb * color_b.rgb;
	vec3 orm = front ? texture(orm_a, UV).rgb : texture(orm_b, UV).rgb;
	vec3 surface = front ? surface_a : surface_b;
	ALBEDO = tex * COLOR.rgb;
	ROUGHNESS = orm.g * surface.x;
	METALLIC = surface.z;
	SPECULAR = 0.5 - 0.35 * clamp((surface.x / 1.1 - 0.5) / 0.4, 0.0, 1.0); // wie tools/textures/gen_materials.py
	AO = orm.r;
	AO_LIGHT_AFFECT = ao_light;
	NORMAL_MAP = front ? texture(normal_a, UV).rgb : texture(normal_b, UV).rgb;
	NORMAL_MAP_DEPTH = surface.y;
}
