import importlib.util
import shutil
import unittest

from test_sven_server_foundations import ROOT, SOURCE
import test_sven_server_shock_weapon as shock_weapon
import test_sven_server_shock_world_native as shock_world


class ShockDrop(unittest.TestCase):
    def test_staged_preparation_does_not_override_strip_deletion(self):
        header = (SOURCE / "dlls/sven_shockrifle.h").read_text()
        self.assertIn("CSvenShockRoach *CreateLivingDrop();", header)
        self.assertIn("StandaloneDropResult DropStandalone();", header)
        self.assertNotIn("void Drop(", header)
        self.assertIn("sven_shockrifle_drop.cpp", (SOURCE / "dlls/CMakeLists.txt").read_text())
        save = (SOURCE / "dlls/sven_shockrifle.cpp").read_text().split("BOOL CSvenShockRifle::Valid", 1)[0]
        self.assertNotIn("m_iDropState", save)

    @unittest.skipUnless(shutil.which("clang++"), "clang++ required")
    def test_actual_standalone_commit_rollback_replacement_and_reentry(self):
        cases = r'''
        for(bool primed:{false,true}){
            CSvenShockRifle candidate;CBasePlayer owner;setupBeam(candidate,owner);candidate.m_iBeamState=0;
            candidate.m_fPrimed=primed;owner.m_rgpPlayerItems[4]=&candidate;owner.pev->weapons=(1u<<28)|(1u<<5);
            auto before=roaches.size();
            assert(candidate.DropStandalone()==candidate.DROP_SUCCEEDED);
            assert(roaches.size()==before+1&&roaches.back()->primed==primed);
            assert(!(roaches.back()->pev->flags&FL_KILLME));
            assert(!candidate.Owner()&&!candidate.m_pPlayer&&!candidate.m_pNext&&candidate.m_fDepleted);
            assert(candidate.m_iDropState==candidate.DROP_FINISHED&&candidate.think==&CBaseEntity::SUB_Remove);
            assert(std::fabs(candidate.pev->nextthink-100.1f)<0.0001f);
            assert(owner.pev->weapons==(1u<<5)&&owner.m_rgAmmo[3]==100&&!owner.m_rgpPlayerItems[4]);
            assert(candidate.DropStandalone()==candidate.DROP_FAILED&&roaches.size()==before+1);
        }
        for(int failure=0;failure<2;failure++){
            CSvenShockRifle candidate;CBasePlayer owner;setupBeam(candidate,owner);candidate.m_iBeamState=0;
            owner.m_rgpPlayerItems[4]=&candidate;owner.pev->weapons=1u<<28;
            auto before=roaches.size();failDropAllocate=failure==0;detachSuccess=failure!=1;
            assert(candidate.DropStandalone()==candidate.DROP_FAILED);failDropAllocate=false;detachSuccess=true;
            assert(candidate.Owner()==&owner&&!candidate.m_fDepleted&&candidate.m_iDropState==candidate.DROP_IDLE);
            assert(owner.m_rgpPlayerItems[4]==&candidate&&owner.pev->weapons==(1u<<28));
            if(roaches.size()>before)assert(roaches.back()->pev->flags&FL_KILLME);
        }
        {
            CSvenShockRifle candidate;CBasePlayer owner;CBasePlayerWeapon replacement;setupBeam(candidate,owner);
            candidate.m_iBeamState=0;replacement.m_iId=28;replacement.m_pPlayer=&owner;owner.pev->weapons=1u<<28;
            detachHook=[&](){owner.m_rgpPlayerItems[4]=&replacement;};
            assert(candidate.DropStandalone()==candidate.DROP_SUCCEEDED);detachHook=nullptr;
            assert(owner.pev->weapons==(1u<<28)&&owner.m_rgpPlayerItems[4]==&replacement);
        }
        {
            CSvenShockRifle candidate;CBasePlayer owner;setupBeam(candidate,owner);candidate.m_iBeamState=0;
            detachHook=[&](){owner.m_rgpPlayerItems[4]=&candidate;};
            assert(candidate.DropStandalone()==candidate.DROP_FAILED);detachHook=nullptr;
            assert(candidate.Owner()==&owner&&!candidate.m_fDepleted&&candidate.m_iDropState==candidate.DROP_IDLE);
            assert(roaches.back()->pev->flags&FL_KILLME);
        }
        {
            CSvenShockRifle candidate;CBasePlayer owner;setupBeam(candidate,owner);candidate.m_iBeamState=0;
            auto before=roaches.size();int beforeFire=fireEvents;
            switchHook=[&](){assert(candidate.DropStandalone()==candidate.DROP_FAILED);candidate.PrimaryAttack();};
            assert(candidate.DropStandalone()==candidate.DROP_SUCCEEDED);switchHook=nullptr;
            assert(roaches.size()==before+1&&fireEvents==beforeFire);
        }
        for(int stage=0;stage<3;stage++){
            auto *candidate=new CSvenShockRifle;CBasePlayer owner;setupBeam(*candidate,owner);candidate->m_iBeamState=0;
            auto remove=[&](){delete candidate;};
            if(stage==0)switchHook=remove;if(stage==1)detachHook=remove;if(stage==2)messageHook=remove;
            assert(candidate->DropStandalone()==CBasePlayerItem::DROP_FAILED);
            switchHook=detachHook=messageHook=nullptr;
            assert(roaches.back()->pev->flags&FL_KILLME);
        }
        {
            CSvenShockRifle candidate;auto *owner=new CBasePlayer;setupBeam(candidate,*owner);candidate.m_iBeamState=0;
            switchHook=[&](){delete owner;};
            assert(candidate.DropStandalone()==candidate.DROP_FAILED);switchHook=nullptr;
            assert(roaches.back()->pev->flags&FL_KILLME);
        }
        {
            CSvenShockRifle candidate;CBasePlayer owner;setupBeam(candidate,owner);candidate.m_iBeamState=0;
            switchHook=[&](){roaches.back()->entry->serialnumber++;};
            assert(candidate.DropStandalone()==candidate.DROP_FAILED);switchHook=nullptr;
            assert(!(roaches.back()->pev->flags&FL_KILLME)&&candidate.Owner()==&owner);
        }
        {
            CSvenShockRifle candidate;CBasePlayer owner;setupBeam(candidate,owner);candidate.m_iBeamState=0;
            switchHook=[&](){candidate.UpdateOnRemove();};
            assert(candidate.DropStandalone()==candidate.DROP_FAILED);switchHook=nullptr;
            assert(roaches.back()->pev->flags&FL_KILLME);
        }
        '''
        shock_weapon.ShockWeapon("runTest").compile_and_run(cases)

    @unittest.skipUnless(shutil.which("clang++"), "clang++ required")
    def test_actual_preparation_identity_cleanup_reentry_and_cancellation(self):
        cases = r'''
        for(bool primed:{false,true}){
            CSvenShockRifle candidate;CBasePlayer owner;setupBeam(candidate,owner);candidate.m_iBeamState=0;
            candidate.m_fPrimed=primed;owner.pev->origin={10,20,30};owner.pev->v_angle={-10,42,3};
            dropCalls.clear();auto beforeMessages=messages.size();
            Vector basis=gpGlobals->v_forward;
            auto *roach=candidate.CreateLivingDrop();assert(roach);
            assert(roach->pev->origin.x==10&&roach->pev->origin.y==20&&roach->pev->origin.z==30);
            assert(roach->pev->angles.y==42&&roach->pev->owner==owner.edict());
            assert(roach->activity==8&&!roach->touch&&roach->primed==primed);
            assert(std::fabs(roach->pev->velocity.z-69.45927f)<0.001f);
            assert(gpGlobals->v_forward.x==basis.x&&gpGlobals->v_forward.y==basis.y&&gpGlobals->v_forward.z==basis.z);
            assert(dropCalls==std::vector<std::string>({"allocate","construct","spawn","direction","activity"}) ||
                   (primed&&dropCalls==std::vector<std::string>({"allocate","construct","spawn","direction","activity","prime"})));
            assert(candidate.Owner()==&owner&&owner.m_rgAmmo[3]==100&&owner.m_pActiveItem==&candidate);
            assert(messages.size()==beforeMessages&&candidate.m_iDropState==candidate.DROP_IDLE);
        }
        {
            CSvenShockRifle candidate;CBasePlayer owner;setupBeam(candidate,owner);candidate.m_iBeamState=0;
            auto before=roaches.size();failDropAllocate=true;
            assert(!candidate.CreateLivingDrop());failDropAllocate=false;
            assert(roaches.size()==before&&candidate.Owner()==&owner&&owner.m_rgAmmo[3]==100);
        }
        for(int stage=0;stage<5;stage++){
            auto *victim=new CSvenShockRifle;CBasePlayer owner;setupBeam(*victim,owner);
            auto destroy=[&](){delete victim;};auto before=roaches.size();
            if(stage==0)dropAllocateHook=destroy;
            if(stage==1)dropConstructHook=destroy;
            if(stage==2)dropSpawnHook=destroy;
            if(stage==3)dropDirectionHook=destroy;
            if(stage==4)dropActivityHook=destroy;
            assert(!victim->CreateLivingDrop());
            dropAllocateHook=dropConstructHook=dropSpawnHook=dropDirectionHook=dropActivityHook=nullptr;
            if(roaches.size()>before)assert(roaches.back()->pev->flags&FL_KILLME);
        }
        for(int stage=0;stage<7;stage++){
            CSvenShockRifle candidate;CBasePlayer owner;setupBeam(candidate,owner);candidate.m_iBeamState=0;
            dropSpawnHook=[&](){
                if(stage==0)owner.entry->serialnumber++;
                if(stage==1)candidate.m_pPlayer=nullptr;
                if(stage==2)candidate.Holster();
                if(stage==3)candidate.UpdateOnRemove();
                if(stage==4)owner.pev->v_angle.x=std::numeric_limits<float>::quiet_NaN();
                if(stage==5)gpGlobals->time=std::numeric_limits<float>::infinity();
                if(stage==6)roaches.back().reset();
            };
            assert(!candidate.CreateLivingDrop());dropSpawnHook=nullptr;gpGlobals->time=100;
            if(roaches.back())assert(roaches.back()->pev->flags&FL_KILLME);
            assert(candidate.m_iDropState==candidate.DROP_IDLE);
        }
        {
            CSvenShockRifle candidate;CBasePlayer owner;setupBeam(candidate,owner);candidate.m_iBeamState=0;
            int beforeFire=fireEvents,beforeBeam=beamEvents;auto before=roaches.size();
            dropSpawnHook=[&](){assert(!candidate.CreateLivingDrop());candidate.PrimaryAttack();candidate.SecondaryAttack();};
            assert(candidate.CreateLivingDrop());dropSpawnHook=nullptr;
            assert(roaches.size()==before+1&&fireEvents==beforeFire&&beamEvents==beforeBeam&&owner.m_rgAmmo[3]==100);
        }
        {
            CSvenShockRifle candidate;CBasePlayer owner;setupBeam(candidate,owner);candidate.m_iBeamState=0;
            dropDirectionHook=[&](){roaches.back()->entry->serialnumber++;};
            assert(!candidate.CreateLivingDrop());dropDirectionHook=nullptr;
            assert(!(roaches.back()->pev->flags&FL_KILLME));
        }
        {
            CSvenShockRifle candidate;CBasePlayer owner;setupBeam(candidate,owner);candidate.m_iBeamState=0;
            dropActivityHook=[&](){generation++;roaches.back().reset();};
            assert(!candidate.CreateLivingDrop());dropActivityHook=nullptr;
        }
        for(int stage=0;stage<7;stage++){
            CSvenShockRifle candidate;CBasePlayer owner;setupBeam(candidate,owner);candidate.m_iBeamState=0;
            if(stage==0)owner.pev->origin.x=std::numeric_limits<float>::quiet_NaN();
            if(stage==1)owner.pev->v_angle.y=std::numeric_limits<float>::infinity();
            if(stage==2)candidate.m_fDepleted=TRUE;
            if(stage==3)candidate.m_fPrimaryActive=TRUE;
            if(stage==4)candidate.m_fSecondaryActive=TRUE;
            if(stage==5)candidate.m_fBeamActive=TRUE;
            if(stage==6)candidate.pev->flags|=FL_KILLME;
            auto before=roaches.size();assert(!candidate.CreateLivingDrop());assert(roaches.size()==before);
        }
        '''
        shock_weapon.ShockWeapon("runTest").compile_and_run(cases)

    @unittest.skipUnless(shutil.which("clang++") and importlib.util.find_spec("unicorn") and
                         all((ROOT / "steam-refs/sven" / name).is_file() for name in ("server.so", "server.dll")),
                         "Optional pinned originals, Unicorn and clang++ required")
    def test_actual_preparation_velocity_matches_original_direction_helpers(self):
        angles = [(0, 0, 0), (0, 0, 75), (-10, 42, 3), (30, -90, -15), (90, 180, 90), (-45, -270, 10)]
        oracle = shock_world.ShockWorldNative("runTest")
        checks = []
        for binary in ("server.so", "server.dll"):
            for aim, direction in zip(angles, oracle.throw_directions(binary, angles)):
                lines = ["{ CSvenShockRifle candidate;CBasePlayer owner;setupBeam(candidate,owner);candidate.m_iBeamState=0;",
                         "owner.pev->v_angle={" + ",".join(map(str, aim)) + "};",
                         "auto *roach=candidate.CreateLivingDrop();assert(roach);"]
                for axis, value in zip(("x", "y", "z"), direction):
                    lines.append(f"assert(std::fabs(roach->pev->velocity.{axis}-({value}*400))<0.001);")
                checks.append("\n".join(lines) + "\n}")
        shock_weapon.ShockWeapon("runTest").compile_and_run("\n".join(checks))


if __name__ == "__main__":
    unittest.main()
