#include <stddef.h>

/*
 * OpenCode extracts a glibc-linked PTY helper at runtime that invokes
 * gnu_get_libc_version(). Upstream Alpine/musl + gcompat omits this symbol.
 * Preloading this shim keeps POST /api/pty working inside the Alpine image.
 */
const char *gnu_get_libc_version(void) { return "2.31"; }
