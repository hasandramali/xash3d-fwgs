#include <cassert>
#include <climits>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
typedef unsigned char byte;
typedef unsigned int uint;
typedef bool qboolean;
typedef long long fs_offset_t;
#define LittleLong(value) (value)
#define Q_min(first, second) ((first) < (second) ? (first) : (second))
#define S_ERROR ""
#define Con_DPrintf(...) ((void)0)
enum { WF_PCMDATA = 1 };
struct file_t { byte bytes[128]; fs_offset_t size, position; } file;
int closes;
bool missing;
file_t *FS_Open(const char *, const char *, bool) { file.position = 0; return missing ? nullptr : &file; }
fs_offset_t FS_FileLength(file_t *input) { return input->size; }
fs_offset_t FS_Tell(file_t *input) { return input->position; }
int FS_Seek(file_t *input, fs_offset_t offset, int mode)
{
    fs_offset_t target = mode == SEEK_SET ? offset : input->position + offset;
    if (target < 0 || target > input->size)
        return -1;
    input->position = target;
    return 0;
}
bool FS_Eof(file_t *input) { return input->position >= input->size; }
fs_offset_t FS_Read(file_t *input, void *target, fs_offset_t length)
{
    fs_offset_t count = Q_min(length, input->size - input->position);
    std::memcpy(target, input->bytes + input->position, count);
    input->position += count;
    return count;
}
void FS_Close(file_t *) { ++closes; }
struct { int soundpool; } host;
struct Allocation
{
    void *memory;
    template<class Type> operator Type *() const { return static_cast<Type *>(memory); }
};
Allocation Mem_Calloc(int, size_t size) { return {std::calloc(1, size)}; }
struct stream_t
{
    file_t *file;
    int size, buffsize, channels, width, rate, type;
    void *ptr;
};
ACTUAL_TYPES
ACTUAL_METHODS
void Write16(int offset, unsigned value)
{
    file.bytes[offset] = value;
    file.bytes[offset + 1] = value >> 8;
}
void Write32(int offset, unsigned value)
{
    Write16(offset, value);
    Write16(offset + 2, value >> 16);
}
void Prepare(int format, int channels, int bits, int blockAlign)
{
    std::memset(&file, 0, sizeof(file));
    file.size = 56;
    std::memcpy(file.bytes, "RIFF", 4);
    Write32(4, file.size - 8);
    std::memcpy(file.bytes + 8, "WAVEfmt ", 8);
    Write32(16, 20);
    Write16(20, format);
    Write16(22, channels);
    Write32(24, 24000);
    Write16(32, blockAlign);
    Write16(34, bits);
    Write16(36, 2);
    Write16(38, 9);
    std::memcpy(file.bytes + 40, "data", 4);
    Write32(44, 8);
}
int main()
{
    assert(!Stream_OpenWAV(nullptr) && !Stream_OpenWAV(""));
    Prepare(1, 1, 16, 2);
    stream_t *stream = Stream_OpenWAV("pcm.wav");
    assert(stream && stream->size == 8 && stream->width == 2 && stream->channels == 1);
    assert(stream->rate == 24000 && stream->buffsize == 48 && !stream->ptr);
    FS_Close(stream->file);
    std::free(stream);
    Prepare(0x11, 1, 4, 8);
    stream = Stream_OpenWAV("ima.wav");
    assert(stream && stream->size == 18 && stream->width == 2 && stream->ptr);
    auto *decoder = static_cast<ima_stream_t *>(stream->ptr);
    assert(decoder->blockAlign == 8 && decoder->decodedBlockBytes == 18 && decoder->cachedBlock == -1);
    FS_Close(stream->file);
    std::free(stream->ptr);
    std::free(stream);
    for (int length = 0; length < 48; ++length)
    {
        Prepare(1, 1, 16, 2);
        file.size = length;
        int previous = closes;
        assert(!Stream_OpenWAV("truncated.wav") && closes == previous + 1);
    }
    Prepare(1, 0, 16, 2);
    assert(!Stream_OpenWAV("channels.wav"));
    Prepare(99, 1, 16, 2);
    assert(!Stream_OpenWAV("format.wav"));
    Prepare(1, 1, 16, 0);
    assert(!Stream_OpenWAV("alignment.wav"));
    Prepare(0x11, 1, 4, 8);
    Write16(38, 0);
    assert(!Stream_OpenWAV("bad_ima.wav"));
    missing = true;
    int previous = closes;
    assert(!Stream_OpenWAV("missing.wav") && closes == previous);
    return 0;
}
