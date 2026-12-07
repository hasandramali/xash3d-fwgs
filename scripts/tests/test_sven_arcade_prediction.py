from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from test_sven_server_foundations import ROOT, SOURCE, function


class ArcadePrediction(unittest.TestCase):
    @unittest.skipUnless(shutil.which("clang++"), "clang++ required")
    def test_touch_four_way_input_and_client_button_translation(self):
        source = (ROOT / "engine/client/input/in_touch.c").read_text()
        actual = function(source, "static void Touch_ResetSticks( void )\n{")
        actual += "\n" + function(source, "static void Touch_ArcadeMove(")
        actual += "\n" + function(source, "void Touch_GetMove(")
        actual += "\n" + function((SOURCE / "cl_dll/input_xash3d.cpp").read_text(), "void IN_ToggleButtons(")
        fixture = (ROOT / "scripts/tests/fixtures/sven_arcade_touch.cpp").read_text()
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary)
            (path / "test.cpp").write_text(fixture.replace("ACTUAL_METHODS", actual))
            subprocess.run(["clang++", "-std=c++14", "-fsanitize=address,undefined",
                            str(path / "test.cpp"), "-o", str(path / "test")], check=True)
            subprocess.run([str(path / "test")], check=True)

    @unittest.skipUnless(shutil.which("clang++"), "clang++ required")
    def test_native_flight_branch_preserves_arcade_buttons(self):
        source = (SOURCE / "pm_shared/pm_shared.c").read_text()
        helper = function(source, "static void PM_MoveFly(")
        movement = function(source, "void PM_PlayerMove(")
        start = movement.index("\tcase MOVETYPE_FLY:")
        end = movement.index("\n\t\tif( !PM_InWater() )", start)
        dispatch = movement[start:end]
        fixture = r'''
#include <cassert>
#include <cstddef>
typedef int qboolean;
enum { IN_JUMP=2, IN_FORWARD=8, IN_BACK=16, IN_MOVELEFT=512,
       IN_MOVERIGHT=1024, IN_RELOAD=8192, FL_FLY=1,
       MOVETYPE_WALK=3, MOVETYPE_FLY=5 };
struct State {
    int flags, oldbuttons, movetype;
    struct { int buttons; float forwardmove, sidemove, upmove; } cmd;
    float velocity[3], basevelocity[3], origin[3];
};
State state, *pmove=&state;
int jumps, waterchecks, traces, walking;
void PM_CheckWater() { ++waterchecks; }
void PM_Jump() { ++jumps; }
void VectorAdd(float *left, float *right, float *out) {
    for (int axis=0; axis<3; ++axis) out[axis]=left[axis]+right[axis];
}
void VectorSubtract(float *left, float *right, float *out) {
    for (int axis=0; axis<3; ++axis) out[axis]=left[axis]-right[axis];
}
void PM_FlyMove() {
    ++traces;
    for (int axis=0; axis<3; ++axis) state.origin[axis]+=state.velocity[axis]*0.01f;
}
HELPER
void Dispatch(bool ladder) {
    void *pLadder=ladder ? &state : NULL;
    switch(state.movetype) {
DISPATCH
        ++walking;
        break;
    }
}
int main() {
    for (int buttons : {IN_FORWARD, IN_BACK, IN_MOVELEFT, IN_MOVERIGHT, IN_RELOAD}) {
        state={}; state.movetype=MOVETYPE_WALK; state.flags=FL_FLY;
        state.cmd.buttons=buttons; state.cmd.forwardmove=255;
        for (int frame=0; frame<200; ++frame) Dispatch(false);
        assert(state.origin[0]==0 && state.origin[1]==0 && state.origin[2]==0);
        assert(state.cmd.buttons==buttons && state.cmd.forwardmove==255);
        assert(state.movetype==MOVETYPE_WALK && walking==0);
        state.flags=0; Dispatch(false); assert(walking==1); walking=0;
    }
    state={}; state.movetype=MOVETYPE_WALK; state.flags=FL_FLY;
    state.basevelocity[0]=100; Dispatch(false);
    assert(state.origin[0]==1 && state.velocity[0]==0);
    state.cmd.buttons=IN_JUMP; Dispatch(true); assert(jumps==0);
    Dispatch(false); assert(jumps==1 && state.cmd.buttons==IN_JUMP);
    state.cmd.buttons=IN_FORWARD; state.oldbuttons=IN_JUMP|IN_RELOAD;
    state.movetype=MOVETYPE_FLY; Dispatch(false);
    assert(state.oldbuttons==IN_RELOAD && waterchecks==traces);
}
'''
        fixture = "#include <initializer_list>\n" + fixture.replace("HELPER", helper).replace("DISPATCH", dispatch)
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary)
            (path / "test.cpp").write_text(fixture)
            subprocess.run(["clang++", "-std=c++14", "-fsanitize=address,undefined",
                            str(path / "test.cpp"), "-o", str(path / "test")], check=True)
            subprocess.run([str(path / "test")], check=True)


if __name__ == "__main__":
    unittest.main()
