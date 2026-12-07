#include <cassert>
#include <cmath>
#include <cstddef>
#include <limits>
using std::isfinite;
#define Q_max(left,right) ((left)>(right)?(left):(right))
#define FBitSet(value,mask) ((value)&(mask))
#define F (1U<<0)
#define B (1U<<1)
#define L (1U<<2)
#define R (1U<<3)
#define T (1U<<4)
#define S (1U<<5)
#define BUTTON_DOWN 1
enum { key_game=1, state_none=0, ca_active=3, FL_FLY=1, MOVETYPE_WALK=3 };
struct touch_button_t { touch_button_t *next; };
struct {
    struct { touch_button_t *first; } list_user;
    bool move_stick, clientonly;
    int state, move_finger, arcade_axis;
    float forward, side, pitch, yaw;
} touch;
struct { int key_dest, state; } cls;
struct frame_t {
    bool valid;
    struct { int flags, deadflag, iuser1; } clientdata;
    struct { int movetype; } playerstate[1];
};
struct { frame_t frames[1]; int parsecountmod, playernum; } cl;
bool cl_sven_proto=true;
struct { float value; } touch_enable;
struct { int state; } in_forward, in_back, in_moveleft, in_moveright;
void Touch_ReleaseStick(touch_button_t *) {}
ACTUAL_METHODS

int Buttons() {
    return (in_forward.state&BUTTON_DOWN ? 8:0) |
           (in_back.state&BUTTON_DOWN ? 16:0) |
           (in_moveleft.state&BUTTON_DOWN ? 512:0) |
           (in_moveright.state&BUTTON_DOWN ? 1024:0);
}
void Sample(float forward, float side, int expected) {
    touch.forward=forward; touch.side=side;
    float output_forward=0, output_side=0, pitch=0, yaw=0;
    Touch_GetMove(&output_forward,&output_side,&pitch,&yaw);
    assert(output_forward==0 || output_side==0);
    IN_ToggleButtons(output_forward,output_side);
    assert(Buttons()==expected);
}
int main() {
    cls.key_dest=key_game; cls.state=ca_active; touch_enable.value=1;
    cl.frames[0].valid=true; cl.frames[0].clientdata.flags=FL_FLY;
    cl.frames[0].playerstate[0].movetype=MOVETYPE_WALK;
    Sample(0.1f,0.12f,0);
    Sample(0.3f,0.02f,8);
    Sample(0.65f,0.68f,8);
    Sample(0.65f,0.9f,1024);
    Sample(0.68f,0.65f,1024);
    Sample(0.9f,0.65f,8);
    Sample(-0.9f,0.1f,16);
    Sample(0.1f,-0.5f,512);
    Sample(0,0,0);
    Sample(0.1f,0.3f,1024);
    touch.arcade_axis=1;
    Touch_ResetSticks(); assert(touch.arcade_axis==0);
    Sample(0.5f,0.51f,1024);
    Sample(std::numeric_limits<float>::quiet_NaN(),0.9f,0);
    Sample(0.9f,std::numeric_limits<float>::infinity(),0);

    for (int reason=0; reason<6; ++reason) {
        frame_t saved=cl.frames[0];
        if(reason==0) cl_sven_proto=false;
        if(reason==1) cl.frames[0].clientdata.flags=0;
        if(reason==2) cl.frames[0].valid=false;
        if(reason==3) cl.frames[0].clientdata.deadflag=1;
        if(reason==4) cl.frames[0].clientdata.iuser1=1;
        if(reason==5) cl.frames[0].playerstate[0].movetype=8;
        touch.forward=0.6f; touch.side=0.4f; touch.arcade_axis=2;
        touch.pitch=2; touch.yaw=3;
        float forward=0, side=0, pitch=0, yaw=0;
        Touch_GetMove(&forward,&side,&pitch,&yaw);
        assert(forward==0.6f && side==0.4f && touch.arcade_axis==0);
        assert(pitch==2 && yaw==3 && touch.pitch==0 && touch.yaw==0);
        cl.frames[0]=saved; cl_sven_proto=true;
    }
    Sample(0.8f,0.1f,8);
    cls.key_dest=0;
    Sample(0.8f,0.1f,0);
    assert(touch.arcade_axis==0);
    cls.key_dest=key_game;
    touch_enable.value=0;
    Sample(0.8f,0.1f,0);
    touch_enable.value=1; touch.state=1;
    Sample(0.8f,0.1f,0);
    touch.state=state_none; touch.move_stick=true; touch.move_finger=-1;
    Sample(0.8f,0.1f,0);
}
