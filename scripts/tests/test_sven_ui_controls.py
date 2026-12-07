from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from test_sven_server_foundations import ROOT, SOURCE, function


class CameraTouchControls(unittest.TestCase):
    @unittest.skipUnless(shutil.which("clang++"), "clang++ required")
    def test_actual_touch_events_and_keyboard_holds(self):
        source = (SOURCE / "cl_dll/sven_ui.cpp").read_text()
        fixture = r'''
#include <cassert>
#include <cstdio>
#include <string>
#include <vector>
#include "sven_ui_controls.h"
#include <VGUI_KeyCode.h>
#define USE_VGUI 1
#define DLLEXPORT
typedef SvenUI::TouchControls Controls;
static Controls cameraControls;
static bool physicalCameraKeys[103];
static bool cameraSuspended, uiCaptured, keyboard;
static int dragFinger=-1, closedKeyboards, exits;
struct Camera {
 bool active=true, keys[103]={}, buttons[3]={};
 float x=.5f, y=.5f;
} camera;
static std::vector<std::string> messages;
struct Engine {
 void Cvar_SetValue(const char *,float) {}
} gEngfuncs;
struct Mobile {
 void pfnEnableTextInput(bool) {}
 void pfnTouchSetClientOnly(bool) {}
} mobile, *gMobileEngfuncs=&mobile;
struct Orbit {
 bool Event(int,int,float,float,float,float) { return false; }
};
struct Hud { Orbit m_TouchOrbit; } gHUD;
bool SvenUI_Capturing() { return camera.active || uiCaptured; }
bool SvenUI_CameraInputActive() { return camera.active && !cameraSuspended; }
void Server(const char *command) { messages.push_back(command); }
void MouseButton(int button,bool down) { camera.buttons[button]=down; }
void Motion(float x,float y) { camera.x=x; camera.y=y; }
void SvenUI_CloseKeyboard() { keyboard=false; ++closedKeyboards; }
int CameraWidth() { return 960; }
int CameraHeight() { return 480; }
struct CameraPanel {
 static void Bounds(int control,int &x,int &y,int &wide,int &tall) {
  Controls::Bounds(control,CameraWidth(),CameraHeight(),x,y,wide,tall);
 }
};
'''
        for signature in ("static void CameraKey(", "static void ReleaseCameraInput(",
                          "static bool TouchCameraKey(", "static void SyncCameraKeys(",
                          "static void PhysicalCameraKey(", "void SvenUI_SuspendCamera("):
            fixture += function(source, signature) + "\n"
        fixture += "void SvenUI_ExitCamera() { ++exits; ReleaseCameraInput(); }\n"
        fixture += function(source, 'extern "C" int DLLEXPORT IN_ClientTouchEvent(')
        fixture += r'''
void Touch(int type,int finger,int control,float horizontal=0,float vertical=0) {
 int x,y,wide,tall; CameraPanel::Bounds(control,x,y,wide,tall);
 assert(IN_ClientTouchEvent(type,finger,(x+wide*(horizontal+1)*.5f)/CameraWidth(),
                           (y+tall*(vertical+1)*.5f)/CameraHeight(),0,0)==1);
}
int main() {
 assert(!cameraControls.enabled && !cameraControls.Busy());
 assert(!cameraControls.Press(-1,1) && !cameraControls.Press(Controls::Count,1));
 assert(!cameraControls.Press(Controls::Pad,1));
 Touch(0,1,Controls::Input); Touch(1,1,Controls::Input);
 assert(cameraControls.enabled && !cameraControls.Busy());
 Touch(0,2,Controls::Pad,.05f,-.8f);
 assert(camera.keys[vgui::KEY_W] && messages.back()=="cam_key 1 32");
 size_t count=messages.size();
 Touch(2,2,Controls::Pad,.09f,-.7f);
 assert(messages.size()==count);
 Touch(0,3,Controls::Control); Touch(0,4,Controls::Space); Touch(0,5,Controls::Use);
 assert(camera.keys[vgui::KEY_LCONTROL] && camera.keys[vgui::KEY_SPACE] && camera.keys[vgui::KEY_E]);
 Touch(2,2,Controls::Pad,.8f,-.7f);
 assert(camera.keys[vgui::KEY_W] && !camera.keys[vgui::KEY_D]);
 Touch(2,2,Controls::Pad,.95f,-.2f);
 assert(!camera.keys[vgui::KEY_W] && camera.keys[vgui::KEY_D]);
 Touch(2,2,Controls::Pad,-.9f,.1f);
 assert(camera.keys[vgui::KEY_A] && !camera.keys[vgui::KEY_D]);
 Touch(2,2,Controls::Pad,.1f,.9f);
 assert(camera.keys[vgui::KEY_S] && !camera.keys[vgui::KEY_A]);
 Touch(2,2,Controls::Pad,.05f,.05f);
 assert(!camera.keys[vgui::KEY_S]);
 PhysicalCameraKey(vgui::KEY_SPACE,true);
 count=messages.size();
 Touch(1,4,Controls::Space);
 assert(messages.size()==count && camera.keys[vgui::KEY_SPACE]);
 PhysicalCameraKey(vgui::KEY_SPACE,false);
 assert(!camera.keys[vgui::KEY_SPACE]);
 PhysicalCameraKey(vgui::KEY_E,true);
 Touch(0,6,Controls::Input); Touch(1,6,Controls::Input);
 assert(!cameraControls.enabled && camera.keys[vgui::KEY_E]);
 assert(!camera.keys[vgui::KEY_LCONTROL] && cameraControls.direction==Controls::None);
 PhysicalCameraKey(vgui::KEY_E,false);
 assert(!camera.keys[vgui::KEY_E]);
 Touch(1,2,Controls::Pad); Touch(1,3,Controls::Control); Touch(1,5,Controls::Use);
 assert(!cameraControls.Busy());
 Touch(0,1,Controls::Input); Touch(1,1,Controls::Input);
 PhysicalCameraKey(vgui::KEY_W,true);
 Touch(0,2,Controls::Pad,0,-.8f);
 PhysicalCameraKey(vgui::KEY_W,false);
 assert(camera.keys[vgui::KEY_W]);
 Touch(1,2,Controls::Pad);
 assert(!camera.keys[vgui::KEY_W]);
 Touch(0,3,Controls::Space); Touch(0,4,Controls::Mouse1);
 keyboard=true;
 SvenUI_SuspendCamera(true);
 assert(cameraSuspended && closedKeyboards==1 && !cameraControls.Busy());
 assert(!camera.keys[vgui::KEY_SPACE] && !camera.buttons[0]);
 PhysicalCameraKey(vgui::KEY_E,true);
 assert(!camera.keys[vgui::KEY_E]);
 assert(IN_ClientTouchEvent(0,1,0,0,0,0)==0);
 SvenUI_SuspendCamera(false);
 assert(cameraControls.enabled && !cameraSuspended);
 Touch(0,2,Controls::Space); Touch(0,3,Controls::Mouse2);
 Touch(0,4,Controls::Exit);
 assert(exits==1 && !cameraControls.Busy() && !camera.keys[vgui::KEY_SPACE] && !camera.buttons[1]);
 for(int height=320;height<=1440;height+=160) {
  int width=height*2;
  for(int control=0;control<Controls::Count;++control) {
   int x,y,wide,tall; Controls::Bounds(control,width,height,x,y,wide,tall);
   assert(wide>0 && tall>0 && x>=0 && y>=0 && x+wide<=width && y+tall<=height);
  }
 }
}
'''
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary)
            (path / "controls.cpp").write_text(fixture)
            subprocess.run(["clang++", "-std=c++11", "-fsanitize=address,undefined",
                            "-fno-sanitize-recover=all", "-I", str(SOURCE / "cl_dll"),
                            "-I", str(SOURCE / "vgui_support/vgui-dev/include"),
                            str(path / "controls.cpp"), "-o", str(path / "controls")], check=True)
            subprocess.run([str(path / "controls")], check=True)

    def test_lifecycle_and_text_alpha(self):
        source = (SOURCE / "cl_dll/sven_ui.cpp").read_text()
        for signature in ("static int CameraMessage(", "void SvenUI_Reset("):
            implementation = function(source, signature)
            self.assertLess(implementation.index("ReleaseCameraInput();"),
                            implementation.index("camera=SvenUI::Camera();"))
            self.assertIn("cameraControls.enabled=false;", implementation)
        self.assertIn("ReleaseCameraInput();", function(source, "void SvenUI_VidInit("))
        self.assertIn("drawSetTextColor(255,255,255,28)", source)


if __name__ == "__main__":
    unittest.main()
