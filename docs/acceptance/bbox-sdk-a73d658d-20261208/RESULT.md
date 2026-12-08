# CANopy F1 offline SDK — compile PASS, target NOT RUN

- Source: `a73d658de6a13fb7fcef920ace2b5c896183846b`. Source tar SHA-256 (native/bbox plus build script): `17d3e1e8d845f1632c9d14b2f4d1a2502508a9fd2d14ecb7aae7188e27f0c218`.
- Existing licensed SDP 8.0, `qcc -Vgcc_ntox86_64 -std=gnu11 -Wall -Wextra -Werror=incompatible-pointer-types`; compiler job exit 0. Host verified both ELF hashes against the SDK job output.
- 9P readiness observed 264.897 seconds from launch (monotonic). One SDK boot, 512 MiB guest, no NIC; host cap 2 GiB RAM, zero swap, 100% CPU, nice 15.
- Both are ELF64 x86-64 PIE using `/usr/lib/ldqnx-64.so.2`, `libc.so.6`, and `libgcc_s.so.1`. The daemon additionally needs `libslog2.so.1`.
- `canopy-bbox`: 24,384 bytes, SHA-256 `114d6679b1927e54e474bd12cb547c406f8d96a1866a208f3cd64b60e3840a68`.
- `canopy-bbox-ctl`: 9,544 bytes, SHA-256 `3cf1f9abb27fa313996c04eeb247528f285cc3a788e5e2ce9131ad39c11d4fe4`.
- ACPI shutdown completed, QEMU and launcher exited 0, no guests remained, canonical lease release verified. No target boot, IFS relink, install, login, or C6 activity.
- The binaries, source archive, raw compiler and serial evidence remain private. This proves compilation, not loading or execution on the stock target.

[Host CI for the exact build source](https://github.com/Mizzen-Studios/canopy-qnx/actions/runs/48170442947).

Private compiler log SHA-256: `2f9a6234a03ded395bd815516b740e7ccf9226544855ed43fb02541cef3ab6e8`. Private serial log SHA-256: `f9541c91a55fa5960cf87ab813702746be1e3f49b9d0dcecffb48341eb0055c6`.
