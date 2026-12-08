#ifndef __QNXNTO__
#error QNX SDP 8 target required
#endif
#include "control.h"
#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

int main(int argc, char **argv)
{
    int cmd = 0, pid = 0;
    if (argc == 3 && !strcmp(argv[1], "arm")) {
        char *end;
        errno = 0;
        long p = strtol(argv[2], &end, 10);
        if (!errno && end != argv[2] && !*end && p > 0 && p <= INT_MAX) {
            pid = (int)p;
            cmd = BBOX_ARM;
        }
    } else if (argc == 2 && !strcmp(argv[1], "clear")) cmd = BBOX_CLEAR;
    if (!cmd) {
        fputs("usage: canopy-bbox-ctl arm PID | clear\n", stderr);
        return 2;
    }
    int fd = open("/dev/canopy/status", O_RDWR);
    if (fd == -1) { perror("open"); return 1; }
    int rc = devctl(fd, cmd, pid ? &pid : NULL, pid ? sizeof(pid) : 0, NULL);
    close(fd);
    if (rc) { errno = rc; perror("devctl"); return 1; }
    return 0;
}
