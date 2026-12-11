# F1 executable choke-point rehearsal — host only

A private PATH-first wrapper calls the production guard's require check
before exec. With the wrapper first, an unguarded probe exited 75 before
QEMU. With a clean /usr/bin:/bin PATH, lookup selected the original
unwrapped binary. PATH precedence is therefore not an enforcement boundary.
No process or service configuration was changed. The wrapper was scoped
to the probe environment; restore by dropping its directory from PATH
(or exiting that invocation). No files were deleted.

- Original emulator, unchanged: cfac2d1293e7cc362fd9a5b0ee7b8a8ce6b4d3abc9711cdcbbd2efb435c9a923
- Private wrapper: b5a9992b41147041d1cafc3715f56f009e06dbfe9d9947fa9ce005eb14525859

Coverage of all retained candidates could not be established. Moving the
package binary to a callable backup would not establish universal coverage
either. No package binary was replaced. The live freeze continued to refuse
the 200 previously listed entries. No inventory install, preflight or guest.

## Clean-environment recheck, 11 December

With the verified wrapper directory first and only the system directories
after it, a fresh environment resolved the emulator name to the wrapper.
The unleased version probe stopped at the guard with exit 75, before the
emulator executed. This proves refusal for that PATH, not coverage of
absolute-path launches or other environments. The freeze was not cleared;
inventory and stock preflight remain untouched.

## Absolute-path re-audit, 11 December

The shared x86-64 emulator is package-managed. The amd64 alias resolves
to that same executable, but the i386 system emulator is a distinct
executable. This is not evidence that an SDK route uses i386; it is
evidence that intercepting the x86-64 name does not by itself establish
an execution boundary. Replacing the package path while keeping a
callable original would also require proving that no retained launcher
can reach the original or another executable. No package path was
modified. Freeze remains unverified; no inventory install or preflight.
