from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from test_sven_server_foundations import SOURCE, function


class TextProtocol(unittest.TestCase):
    @unittest.skipUnless(shutil.which("clang++"), "clang++ required for text fixture")
    def test_actual_clientprint_center_wire(self):
        util = (SOURCE / "dlls/util.cpp").read_text()
        fixture = r'''
#include <assert.h>
#include <string.h>
#include <vector>
struct entvars_t {};
static entvars_t player;
static int gmsgTextMsg=91;
static int begins=0,ends=0;
static std::vector<unsigned char> packet;
#define MSG_ONE 1
static void Begin(int destination,int message,const void *origin,entvars_t *recipient) {
    assert(destination==MSG_ONE && message==gmsgTextMsg);
    assert(!origin && recipient==&player); begins++; packet.clear();
}
static void WriteByte(int value) { packet.push_back(value); }
static void WriteString(const char *value) {
    packet.insert(packet.end(),value,value+strlen(value)+1);
}
static void End() { ends++; }
#define MESSAGE_BEGIN(destination,message,origin,recipient) Begin(destination,message,origin,recipient)
#define WRITE_BYTE(value) WriteByte(value)
#define WRITE_STRING(value) WriteString(value)
#define MESSAGE_END() End()
'''
        fixture += function(util, "void ClientPrint( entvars_t *client,")
        fixture += r'''
int main() {
    const char *messages[]={"Respawn allowed in 6 seconds","Respawn allowed in 1 second","You can respawn now!"};
    for(const char *text : messages) {
        ClientPrint(&player,4,text,nullptr,nullptr,nullptr,nullptr);
        assert(packet.size()==strlen(text)+2 && packet[0]==4);
        assert(!strcmp(reinterpret_cast<const char *>(packet.data()+1),text));
    }
    gmsgTextMsg=23;
    ClientPrint(&player,4,"%s", "ready",nullptr,nullptr,nullptr);
    assert(packet.size()==10 && packet[0]==4);
    assert(!strcmp(reinterpret_cast<const char *>(packet.data()+1),"%s"));
    assert(!strcmp(reinterpret_cast<const char *>(packet.data()+4),"ready"));
    assert(begins==4 && ends==4);
}
'''
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "text.cpp"
            executable = Path(directory) / "text"
            source.write_text(fixture)
            subprocess.run(["clang++", "-std=c++11", "-fsanitize=address,undefined",
                            "-fno-sanitize-recover=all", str(source), "-o", str(executable)], check=True)
            subprocess.run([str(executable)], check=True)
