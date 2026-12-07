from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

from test_sven_server_foundations import SOURCE, function


class TouchOrbit(unittest.TestCase):
    @unittest.skipUnless(shutil.which("clang++"), "clang++ required")
    def test_mouse_hold_wheel_and_touch_lock_lifecycle(self):
        source = (SOURCE / "cl_dll/sven_ui.cpp").read_text()
        header = (SOURCE / "cl_dll/hud.h").read_text()
        start = header.index("class CHudTouchOrbit :")
        declaration = header[start:header.index("\n};", start) + 3]
        fixture = r'''
#include <cassert>
#include <cmath>
#include <map>
#include <string>
#include <limits>
#include "keydefs.h"
#define USE_VGUI 0
#define DLLEXPORT
#define Q_min(first,second) ((first)<(second)?(first):(second))
#define Q_max(first,second) ((first)>(second)?(first):(second))
#define HUD_ACTIVE 1
typedef int qboolean;
struct CHudBase { int m_iFlags; };
'''
        fixture += declaration
        fixture += r'''
struct Hud {
 CHudTouchOrbit m_TouchOrbit;
 int m_iIntermission=0;
 void AddHudElem(CHudBase *) {}
} gHUD;
struct Engine {
 std::map<std::string,float> values;
 float time=10;
 float pfnGetCvarFloat(const char *name) { return values[name]; }
 void Cvar_SetValue(const char *name,float value) { values[name]=value; }
 float GetClientTime() { return time; }
} gEngfuncs;
static bool thirdperson, captured;
bool CL_IsThirdPerson() { return thirdperson; }
bool SvenUI_Capturing() { return captured; }
bool SvenUI_CameraInputActive() { return captured; }
int SvenUI_Key(int,int) { return 0; }
static const int ScreenWidth=960, ScreenHeight=480;
static int drawnEdges;
void FillRGBA(int,int,int,int,int,int,int,int alpha) { assert(alpha==100); ++drawnEdges; }
'''
        fixture += "\n".join(re.findall(r"^#define TOUCH_ORBIT_.*$", source, re.MULTILINE))
        fixture += "\n" + function(source, "static void TouchOrbitRect(")
        for signature in ("int CHudTouchOrbit::Init(", "int CHudTouchOrbit::VidInit(",
                          "void CHudTouchOrbit::BeginSession(", "void CHudTouchOrbit::Reset(",
                          "void CHudTouchOrbit::StartMouseMove(", "void CHudTouchOrbit::EndMouseMove(",
                          "bool CHudTouchOrbit::MouseMove(", "bool CHudTouchOrbit::MouseWheel(",
                          "int CHudTouchOrbit::Draw(", "int CHudTouchOrbit::Event(",
                          "void CHudTouchOrbit::Cancel("):
            fixture += function(source, signature) + "\n"
        fixture += function((SOURCE / "cl_dll/input.cpp").read_text(), "int DLLEXPORT HUD_Key_Event( int down, int keynum, const char *pszCurrentBinding )\n{")
        camera = (SOURCE / "cl_dll/in_camera.cpp").read_text()
        fixture += function(camera, "void CAM_StartMouseMove(") + "\n"
        fixture += function(camera, "void CAM_EndMouseMove(") + "\n"
        fixture += r'''
float Value(const char *name) { return gEngfuncs.pfnGetCvarFloat(name); }
void Tap(int finger) {
 assert(gHUD.m_TouchOrbit.Event(0,finger,.5f,.5f,0,0));
 assert(gHUD.m_TouchOrbit.Event(1,finger,.5f,.5f,0,0));
 gEngfuncs.time+=.1f;
}
void Baseline() {
 gHUD.m_TouchOrbit.Cancel();
 gEngfuncs.values={{"cam_idealyaw",0},{"cam_idealpitch",12},{"cam_idealdist",31},{"cam_zoffset",4}};
}
int main() {
 auto &orbit=gHUD.m_TouchOrbit;
 orbit.Init(); Baseline();
 CAM_StartMouseMove();
 assert(!orbit.MouseMove(20,30) && !orbit.MouseWheel(1));
 assert(Value("cam_zoffset")==4);
 thirdperson=true;
 CAM_StartMouseMove();
 assert(Value("cam_zoffset")==-16);
 orbit.Draw(0); assert(drawnEdges==4);
 assert(orbit.MouseMove(20,30));
 assert(Value("cam_idealyaw")==20 && Value("cam_idealpitch")==42);
 CAM_StartMouseMove();
 assert(orbit.MouseMove(5,1000));
 assert(Value("cam_idealyaw")==25 && Value("cam_idealpitch")==90);
 assert(HUD_Key_Event(1,K_MWHEELUP,"invprev")==0 && Value("cam_idealdist")==21);
 assert(HUD_Key_Event(0,K_MWHEELUP,"invprev")==0 && Value("cam_idealdist")==21);
 assert(HUD_Key_Event(1,K_MWHEELDOWN,"invnext")==0 && Value("cam_idealdist")==31);
 for(int index=0;index<100;++index) orbit.MouseWheel(1);
 assert(Value("cam_idealdist")==-150);
 for(int index=0;index<100;++index) orbit.MouseWheel(-1);
 assert(Value("cam_idealdist")==150);
 assert(orbit.MouseMove(std::numeric_limits<float>::quiet_NaN(),0));
 assert(Value("cam_idealyaw")==25);
 gEngfuncs.time+=100; orbit.Draw(0);
 assert(orbit.MouseWheel(1));
 CAM_EndMouseMove();
 assert(!orbit.MouseMove(1,2) && HUD_Key_Event(1,K_MWHEELUP,"invprev")==1);
 gEngfuncs.time+=6.99f; orbit.Draw(0);
 assert(Value("cam_zoffset")==-16);
 gEngfuncs.time+=.02f; orbit.Draw(0);
 assert(Value("cam_idealyaw")==0 && Value("cam_idealpitch")==12);
 assert(Value("cam_idealdist")==31 && Value("cam_zoffset")==4);
 Baseline(); Tap(1); Tap(1);
 assert(orbit.MouseWheel(1));
 CAM_StartMouseMove(); CAM_EndMouseMove();
 gEngfuncs.time+=100; orbit.Draw(0);
 assert(orbit.MouseWheel(1));
 Tap(1); Tap(1);
 assert(!orbit.MouseWheel(1));
 orbit.Reset(); assert(Value("cam_zoffset")==4);
 CAM_StartMouseMove(); thirdperson=false; orbit.Draw(0);
 assert(Value("cam_zoffset")==4 && !orbit.MouseMove(1,1));
 CAM_EndMouseMove(); thirdperson=true;
 captured=true; CAM_StartMouseMove(); captured=false;
 assert(!orbit.MouseWheel(1));
 gHUD.m_iIntermission=1; CAM_StartMouseMove(); gHUD.m_iIntermission=0;
 assert(!orbit.MouseWheel(1));
 CAM_StartMouseMove(); orbit.Reset();
 assert(!orbit.MouseWheel(1) && Value("cam_zoffset")==4);
 Baseline(); Tap(1); Tap(1);
 assert(orbit.MouseWheel(1));
 orbit.Event(0,2,.75f,.5f,0,0); orbit.Event(0,3,.85f,.5f,0,0);
 float before=Value("cam_idealdist");
 orbit.Event(2,3,.95f,.5f,.1f,0);
 assert(Value("cam_idealdist")<before);
 orbit.Reset();
}
'''
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary)
            (path / "orbit.cpp").write_text(fixture)
            subprocess.run(["clang++", "-std=c++11", "-fsanitize=address,undefined",
                            "-fno-sanitize-recover=all", "-I", str(SOURCE / "engine"),
                            str(path / "orbit.cpp"), "-o", str(path / "orbit")], check=True)
            subprocess.run([str(path / "orbit")], check=True)

    def test_mouse_routing_and_firstperson_cleanup(self):
        source = (SOURCE / "cl_dll/input_xash3d.cpp").read_text()
        movement = function(source, "void FWGSInput::IN_Move(")
        self.assertIn("if( gHUD.m_TouchOrbit.MouseMove( rel_yaw, rel_pitch ) )\n\t\trel_yaw = rel_pitch = 0;", movement)
        self.assertLess(movement.index("m_TouchOrbit.MouseMove"), movement.index("viewangles[YAW] += rel_yaw"))
        source = (SOURCE / "cl_dll/input_goldsource.cpp").read_text()
        movement = function(source, "void GoldSourceInput::IN_MouseMove (")
        self.assertIn("mouse_x = mouse_y = 0;", movement)
        self.assertLess(movement.index("m_TouchOrbit.MouseMove"), movement.index("cmd->sidemove"))
        source = (SOURCE / "cl_dll/in_camera.cpp").read_text()
        for signature in ("void CAM_ToFirstPerson( void )", "void CAM_ClearStates( void )"):
            self.assertIn("m_TouchOrbit.Cancel();", function(source, signature))
        source = (SOURCE / "cl_dll/input_mouse.cpp").read_text()
        self.assertIn("m_TouchOrbit.EndMouseMove();", function(source, 'extern "C" void DLLEXPORT IN_ClearStates('))


if __name__ == "__main__":
    unittest.main()
