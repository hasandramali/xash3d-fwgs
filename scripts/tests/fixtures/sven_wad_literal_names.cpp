#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <vector>

typedef bool qboolean;
typedef char string[256];
ACTUAL_TYPES
struct dlumpinfo_t {
    int32_t filepos, disksize, size;
    signed char type;
    unsigned char compressed;
    uint16_t padding;
    char name[16];
};
static_assert(sizeof(dlumpinfo_t) == 32, "WAD directory entry width");
struct wfile_t { dlumpinfo_t *lumps; int numlumps; };
struct searchpath_t { const char *filename; wfile_t *wad; };
#define Q_strcmp strcmp
#define Q_stricmp strcasecmp
#define Q_strlen strlen
#define Q_strrchr strrchr
#define Q_strpbrk strpbrk
#define Q_snprintf snprintf
#define Q_min(first, second) ((first) < (second) ? (first) : (second))
#define unlikely(value) (value)
#define COM_StringEmpty(text) (!(text)[0])
#define COM_StringEmptyOrNULL(text) (!(text) || !(text)[0])
static void Q_strncpy(char *destination, const char *source, size_t size) {
    if(size) snprintf(destination, size, "%s", source);
}
static const char *Q_stristr(const char *text, const char *needle) {
    for(; *text; ++text)
        if(!strncasecmp(text, needle, strlen(needle))) return text;
    return NULL;
}
ACTUAL_FUNCTIONS

static int Compare(const void *first, const void *second) {
    return strcasecmp(static_cast<const dlumpinfo_t *>(first)->name,
                      static_cast<const dlumpinfo_t *>(second)->name);
}
static void Expect(searchpath_t *search, const char *query, const char *expected) {
    char fixed[16] = {};
    int index = FS_FindFile_WAD(search, query, fixed, sizeof(fixed));
    if(!expected) { assert(index == -1); return; }
    if(index < 0) fprintf(stderr, "Missing WAD key: %s\n", query);
    assert(index >= 0 && index < search->wad->numlumps);
    assert(!strcasecmp(search->wad->lumps[index].name, expected));
    assert(!strcasecmp(fixed, expected));
    assert(FS_FindFile_WAD(search, query, NULL, 0) == index);
    char tiny[2] = {};
    assert(FS_FindFile_WAD(search, query, tiny, sizeof(tiny)) == index);
    assert(tiny[1] == 0);
}
int main(int argc, char **argv) {
    dlumpinfo_t entries[6] = {};
    const char *names[] = {"qed\\black", "qed/door", "door", "a.b\\tile", "123456789012345", "mixed"};
    for(int index = 0; index < 6; ++index) {
        Q_strncpy(entries[index].name, names[index], sizeof(entries[index].name));
        entries[index].type = TYP_MIPTEX;
    }
    qsort(entries, 6, sizeof(entries[0]), Compare);
    wfile_t archive = {entries, 6};
    searchpath_t search = {"svencoop_downloads/skyscrap.wad", &archive};
    Expect(&search, "qed\\black.mip", "qed\\black");
    Expect(&search, "qed/door.mip", "qed/door");
    Expect(&search, "a.b\\tile.mip", "a.b\\tile");
    Expect(&search, "SKYSCRAP.WAD/qed\\BLACK.MIP", "qed\\black");
    Expect(&search, "skyscrap.wad\\qed\\black.mip", "qed\\black");
    Expect(&search, "svencoop_downloads/skyscrap.wad/qed/door.mip", "qed/door");
    Expect(&search, "door.mip", "door");
    Expect(&search, "skyscrap/door.mip", "door");
    Expect(&search, "skyscrap.wad/door.mip", "door");
    Expect(&search, "123456789012345.mip", "123456789012345");
    Expect(&search, "other.wad/door.mip", NULL);
    Expect(&search, "other.wad/qed/door.mip", NULL);
    Expect(&search, "other/door.mip", NULL);
    Expect(&search, "skyscrap.wad/absent/door.mip", NULL);
    Expect(&search, "qed\\black.txt", NULL);
    Expect(&search, "door.exe", NULL);
    Expect(&search, "1234567890123456.mip", NULL);
    Expect(&search, "door.*", "door");
    Expect(&search, "door", "door");
    if(argc > 1) {
        FILE *input = fopen(argv[1], "rb");
        assert(input);
        char magic[4]; int32_t count, offset;
        assert(fread(magic, 4, 1, input) == 1 && !memcmp(magic, "WAD3", 4));
        assert(fread(&count, 4, 1, input) == 1 && count > 0 && count <= 65535);
        assert(fread(&offset, 4, 1, input) == 1 && offset >= 12);
        std::vector<dlumpinfo_t> lumps(count);
        assert(!fseek(input, offset, SEEK_SET));
        assert(fread(lumps.data(), sizeof(dlumpinfo_t), count, input) == (size_t)count);
        fclose(input);
        qsort(lumps.data(), count, sizeof(dlumpinfo_t), Compare);
        archive.lumps = lumps.data(); archive.numlumps = count;
        for(int index = 2; index < argc; ++index) {
            char query[256];
            snprintf(query, sizeof(query), "%s.mip", argv[index]);
            Expect(&search, query, argv[index]);
            snprintf(query, sizeof(query), "skyscrap.wad/%s.mip", argv[index]);
            Expect(&search, query, argv[index]);
        }
    }
}
