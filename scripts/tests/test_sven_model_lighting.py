from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from test_sven_server_foundations import ROOT, function


ORIGINAL_LIGHT_LOOP = """
	for( uint lnum = 0; lnum < MAX_DLIGHTS; lnum++ )
	{
		const dlight_t *dl = &gp_dlights[lnum];
		if( dl->die < time || !r_dynamic->value )
			continue;
		vec3_t dist;
		VectorSubtract( ent->origin, dl->origin, dist );
		float radius = VectorLength( dist );
		float add = dl->radius - radius;
		if( add > 0.0f )
		{
			total += add;
			if( radius > 1.0f )
				VectorScale( dist, add / radius, dist );
			else
				VectorScale( dist, add, dist );
			VectorAdd( lightDir, dist, lightDir );
			finalLight[0] += dl->color.r * ( add / 256.0f );
			finalLight[1] += dl->color.g * ( add / 256.0f );
			finalLight[2] += dl->color.b * ( add / 256.0f );
		}
	}
"""


class ModelLighting(unittest.TestCase):
    @unittest.skipUnless(shutil.which("clang++"), "clang++ required")
    def test_lighting_and_normal_color_results(self):
        lighting = (ROOT / "ref/common/ref_light.c").read_text()
        actual = function(lighting, "void R_EntityDynamicLight(")
        start = actual.index("\n\tfor( uint lnum = 0;")
        end = actual.index("\n\tfloat scale;", start)
        baseline = (actual[:start] + ORIGINAL_LIGHT_LOOP + actual[end:]).replace(
            "void R_EntityDynamicLight(", "void OriginalEntityLight(", 1)
        studio = (ROOT / "ref/gl/gl_studio.c").read_text()
        draw = function(studio, "static void R_StudioDrawPoints(")
        start = draw.index("\n\tif( !g_studio.numlocallights )\n\t{")
        end = draw.index("\n\tif( r_studio_sort_textures.value", start)
        cache = "static void CacheNormalColors(int k)\n{" + draw[start:end] + "\n}"
        color = function(studio, "static void R_StudioSetColorArray(")
        original_color = color[:color.index("\n\tif( !g_studio.numlocallights )")]
        original_color += "\n\tR_LightLambert( g_studio.lightpos[ptricmds[0]], pstudionorms[ptricmds[1]], lv, color );\n}"
        original_color = original_color.replace("R_StudioSetColorArray(", "OriginalSetColorArray(", 1)
        fixture = (ROOT / "scripts/tests/fixtures/sven_model_lighting.cpp").read_text()
        source = fixture.replace("ACTUAL_ENTITY", actual + "\n" + baseline)
        source = source.replace("ACTUAL_STUDIO", function(studio, "static void R_LightLambert(")
                                + "\n" + color + "\n" + original_color + "\n" + cache)
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            (folder / "test.cpp").write_text(source)
            for contraction in ("off", "fast"):
                subprocess.run(["clang++", "-std=c++14", "-O2", "-ffp-contract=" + contraction,
                                "-DTEST_FP_CONTRACTION=" + str(int(contraction == "fast")),
                                "-Wno-c++11-narrowing", "-fsanitize=address,undefined",
                                "-fno-sanitize-recover=all", str(folder / "test.cpp"),
                                "-o", str(folder / "test")], check=True)
                subprocess.run([str(folder / "test")], check=True)

    def test_cache_is_local_to_each_submodel_and_vertex_work_is_gated(self):
        studio = (ROOT / "ref/gl/gl_studio.c").read_text()
        draw = function(studio, "static void R_StudioDrawPoints(")
        self.assertIn("byte\t\tnormalcolors[MAXSTUDIOVERTS][3];", studio)
        self.assertLess(draw.index("R_StudioLightingColor("), draw.index("g_studio.normalcolors[normal]"))
        self.assertLess(draw.index("g_studio.normalcolors[normal]"), draw.index("R_StudioSubmitMesh("))
        self.assertIn("if( g_studio.numlocallights )\n\t\t\t\tR_LightStrength(", draw)
        self.assertIn("if( g_studio.numlocallights )\n\t\t{\n\t\t\tfor( int i = 0; i < numverts; i++ )\n\t\t\t\tR_LightStrength(", draw)


if __name__ == "__main__":
    unittest.main()
