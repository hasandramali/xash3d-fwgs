# WAD texture names containing path separators

## Report and evidence

On `qe_skyscrap1`, some doors and other brush surfaces displayed the
purple/black missing-texture checker. The supplied `engine.log` contains
38 `Unable to find qed\...mip` messages during BSP loading, even though
`svencoop_downloads/skyscrap.wad` was mounted successfully (228 entries).

Read-only inspection of the supplied game data established:

- The BSP uses 206 external textures and lists `halflife.wad`,
  `skyscrap.wad`, and `xeno.wad` in its worldspawn.
- All 206 texture names exist in those three WAD directories.
- 38 texture names contain a literal backslash, such as `qed\black`.
  The matching WAD directory entries contain that same character.
- `Mod_LoadTextureFromWadList` passes the complete texture key to
  `FindFileInArchive`. `FS_FindFile_WAD` incorrectly treated the embedded
  separator as a filesystem directory, inferred `qed.wad`, and rejected
  the archive. `COM_FileBase` would also strip the texture-name prefix.

This establishes an engine lookup bug, rather than a missing FastDL file,
for the 38 reported texture failures. No reference-binary disassembly is
needed to establish this specific mismatch.

Supplied file SHA-256 identities:

```text
qe_skyscrap1.bsp 18bbd5c83b6a8e87b192acdc0065477fc04c622cd2ff09996ccd42eb742aa63f
skyscrap.wad f0c78b938b9e38a5b6815845492d294ca8ff69eb82889a2181324515af993f96
halflife.wad 38ababf773463fdf6133005d13e543098fc42392b458057f239469b764691300
xeno.wad d63e152db6d950f671356c4da0d8a1966e0d940a2166b61678e3a6d46644cd7c
```

## Fix and validation

WAD lookup first recognizes an explicit `.wad/` or `.wad\` archive qualifier
and verifies that it matches the selected archive. It then searches the
literal lump name, removing only the synthetic file extension. Legacy
unqualified and extensionless archive-name lookups remain supported.

The change does not rewrite BSP/WAD data, normalize literal separators,
change texture quality, or add map-specific name mappings.

`scripts/tests/test_sven_wad_literal_names.py` compiles the actual lookup,
binary-search, extension/type, and path-helper functions under ASan/UBSan.
It covers literal slash/backslash names, case-insensitive lookup, explicit
archive restrictions, legacy syntax, maximum-length names, wrong types,
and bounded output buffers. When the supplied `skyscrap.wad` is available,
it also checks every miptexture directory entry through both plain and
archive-qualified lookup.

The complete modified `filesystem/wad.c` translation unit compiled for
Android ARMv7 and ARM64 using the local Clang/Android headers. A full APK
build and visual in-game confirmation remain outstanding.
