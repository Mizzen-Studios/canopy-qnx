#ifndef __QNXNTO__
#error QNX SDP 8 target required
#endif
#define _QNX_SOURCE 1
#include "bbox.h"
#include "control.h"
#include <sys/can_dcmd.h>
#include <sys/dispatch.h>
#include <sys/iofunc.h>
#include <sys/neutrino.h>
#include <sys/procfs.h>
#include <sys/procmgr.h>
#include <sys/resmgr.h>
#include <sys/slog2.h>
#include <errno.h>
#include <fcntl.h>
#include <inttypes.h>
#include <limits.h>
#include <pthread.h>
#include <sched.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>

enum { DIED = _PULSE_CODE_MINAVAIL, CREATED, TICK };
static pthread_mutex_t lock = PTHREAD_MUTEX_INITIALIZER;
static struct bbox box;
static char incident[BBOX_JSON];
static int incident_len;
static const char *driver_path;
static slog2_buffer_t logbuf;
static int channel, coid;
static iofunc_attr_t attrs[3];
static int fatal;

static uint64_t now_ns(void)
{
    struct timespec t;
    if (clock_gettime(CLOCK_MONOTONIC, &t) == -1) abort();
    return (uint64_t)t.tv_sec * 1000000000 + (uint64_t)t.tv_nsec;
}

static void phase_log(void)
{
    slog2f(logbuf, 0, SLOG2_INFO, "phase=%d dead=%d new=%d", box.phase, box.dead_pid, box.new_pid);
}

static int bound_ctl(int fd, int cmd, void *data, size_t len)
{
    uint64_t timeout = 2000000;
    if (TimerTimeout(CLOCK_MONOTONIC, _NTO_TIMEOUT_SEND | _NTO_TIMEOUT_REPLY,
                     NULL, &timeout, NULL) == -1) return errno;
    return devctl(fd, cmd, data, len, NULL);
}

static int driver(int pid)
{
    struct { procfs_debuginfo info; char path[PATH_MAX]; } exe = {0};
    char path[64];
    snprintf(path, sizeof(path), "/proc/%d/as", pid);
    int fd = open(path, O_RDONLY | O_NONBLOCK);
    if (fd == -1) return 0;
    int rc = bound_ctl(fd, DCMD_PROC_MAPDEBUG_BASE, &exe, sizeof(exe));
    close(fd);
    const char *name = exe.info.path;
    return rc == EOK && memchr(name, 0, sizeof(exe) - (size_t)(name - (const char *)&exe)) &&
           strcmp(name, driver_path) == 0;
}

static void close_can(int *rx, int *tx)
{
    if (*rx != -1) close(*rx);
    if (*tx != -1) close(*tx);
    *rx = *tx = -1;
}

static void traffic(int *rx, int *tx)
{
    if (*rx == -1 || *tx == -1) {
        close_can(rx, tx);
        *rx = open("/dev/can0/rx0", O_RDWR | O_NONBLOCK);
        *tx = open("/dev/can0/tx0", O_RDWR | O_NONBLOCK);
        if (*rx == -1 || *tx == -1) {
            close_can(rx, tx);
            return;
        }
    }
    for (unsigned i = 0; i < 4; ++i) {
        struct can_msg m = {0};
        int rc = bound_ctl(*rx, CAN_DEVCTL_RX_FRAME_RAW_NOBLOCK, &m, sizeof(m));
        if (rc == EAGAIN) return;
        if (rc != EOK) break;
        if (m.mid != (0x123u << 18) || m.ext.is_extended_mid || m.len != 4) continue;
        uint64_t seen = now_ns();
        uint32_t seq = (uint32_t)m.dat[0] | (uint32_t)m.dat[1]<<8 |
                       (uint32_t)m.dat[2]<<16 | (uint32_t)m.dat[3]<<24;
        struct can_msg echo = {0};
        echo.mid = 0x124u << 18;
        echo.len = 4;
        memcpy(echo.dat, m.dat, 4);
        if (bound_ctl(*tx, CAN_DEVCTL_TX_FRAME_RAW, &echo, sizeof(echo)) != EOK) break;
        bbox_echo(&box, seq, seen, now_ns());
        if (box.phase == BBOX_DONE) {
            incident_len = bbox_json(&box, incident, sizeof(incident), "QNX");
            if (incident_len < 0) box.phase = BBOX_INVALID;
        }
        if (box.phase != BBOX_ARMED) return;
    }
    /* Unexpected IPC/backlog: release stale descriptors and retry on next tick. */
    close_can(rx, tx);
}

static void *worker(void *unused)
{
    (void)unused;
    int rx = -1, tx = -1;
    struct { int pid; uint64_t ns; } candidates[32];
    unsigned count = 0, next = 0;
    for (;;) {
        struct _pulse pulse;
        if (MsgReceivePulse(channel, &pulse, sizeof(pulse), NULL) == -1) {
            if (errno == EINTR) continue;
            pthread_mutex_lock(&lock);
            fatal = 1;
            box.phase = BBOX_INVALID;
            phase_log();
            pthread_mutex_unlock(&lock);
            break;
        }
        uint64_t ns = now_ns();
        enum bbox_phase before;
        pthread_mutex_lock(&lock);
        before = box.phase;
        int pid = pulse.value.sival_int;
        if (pulse.code == DIED) {
            bbox_death(&box, pid, ns);
            if (box.phase != before) {
                count = next = 0;
                close_can(&rx, &tx);
            }
            for (unsigned i = 0; i < count; ++i)
                if (candidates[i].pid == pid) candidates[i].pid = 0;
        } else if (pulse.code == CREATED && box.phase == BBOX_DEAD && pid > 0 && pid != box.dead_pid) {
            candidates[next].pid = pid;
            candidates[next].ns = ns;
            next = (next + 1) % 32;
            if (count < 32) ++count;
        } else if (pulse.code == TICK) {
            if ((box.phase == BBOX_DEAD || box.phase == BBOX_REPLACED) &&
                ns - box.death > UINT64_C(5000000000)) box.phase = BBOX_INVALID;
            if (box.phase == BBOX_DEAD) {
                for (unsigned i = 0; i < count; ++i) {
                    if (candidates[i].pid && driver(candidates[i].pid)) {
                        bbox_replacement(&box, candidates[i].pid, candidates[i].ns);
                        phase_log();
                        before = box.phase;
                        break;
                    }
                }
            }
            if (box.phase == BBOX_ARMED || box.phase == BBOX_REPLACED) traffic(&rx, &tx);
            else close_can(&rx, &tx);
        }
        if (box.phase != before) phase_log();
        pthread_mutex_unlock(&lock);
    }
    close_can(&rx, &tx);
    return NULL;
}

static int read_node(resmgr_context_t *ctp, io_read_t *msg, iofunc_ocb_t *ocb)
{
    int status = iofunc_read_verify(ctp, msg, ocb, NULL);
    if (status != EOK) return status;
    if ((msg->i.xtype & _IO_XTYPE_MASK) != _IO_XTYPE_NONE) return ENOSYS;
    char text[160];
    pthread_mutex_lock(&lock);
    const char *data = incident;
    int len = incident_len;
    if (ocb->attr == &attrs[0]) {
        len = snprintf(text, sizeof(text), "{\"phase\":%d,\"ready\":%s,\"ring_frames\":%u}\n",
                       box.phase, incident_len > 0 ? "true" : "false", box.count);
        data = text;
    } else if (len <= 0) {
        pthread_mutex_unlock(&lock);
        return ENODATA;
    }
    int n = 0;
    if (ocb->offset >= 0 && ocb->offset < len) {
        n = len - (int)ocb->offset;
        if ((unsigned)n > msg->i.nbytes) n = (int)msg->i.nbytes;
        if (resmgr_msgwrite(ctp, data + ocb->offset, n, 0) == -1) {
            status = errno;
            pthread_mutex_unlock(&lock);
            return status;
        }
        ocb->offset += n;
    }
    pthread_mutex_unlock(&lock);
    _IO_SET_READ_NBYTES(ctp, n);
    return _RESMGR_NPARTS(0);
}

static int control_node(resmgr_context_t *ctp, io_devctl_t *msg, iofunc_ocb_t *ocb)
{
    int status = iofunc_devctl_default(ctp, msg, ocb);
    if (status != _RESMGR_DEFAULT) return status;
    if (ocb->attr != &attrs[0] || !(ocb->ioflag & _IO_FLAG_WR)) return EPERM;
    pthread_mutex_lock(&lock);
    status = EOK;
    if (msg->i.dcmd == BBOX_CLEAR && msg->i.nbytes == 0) {
        memset(&box, 0, sizeof(box));
        incident_len = 0;
    } else if (msg->i.dcmd == BBOX_ARM && msg->i.nbytes == sizeof(int) &&
               ctp->info.msglen >= (int)(sizeof(msg->i) + sizeof(int))) {
        int pid;
        memcpy(&pid, _DEVCTL_DATA(msg->i), sizeof(pid));
        if (box.phase != BBOX_IDLE || fatal) status = EBUSY;
        else if (pid <= 0 || !driver(pid)) status = ESRCH;
        else bbox_arm(&box, pid);
    } else status = EINVAL;
    if (status == EOK) phase_log();
    pthread_mutex_unlock(&lock);
    if (status != EOK) return status;
    memset(&msg->o, 0, sizeof(msg->o));
    return _RESMGR_PTR(ctp, &msg->o, sizeof(msg->o));
}

/* The resmgr callback table takes an opaque OCB; iofunc supplies its value. */
static int read_handler(resmgr_context_t *ctp, io_read_t *msg, void *ocb)
{
    return read_node(ctp, msg, ocb);
}

static int devctl_handler(resmgr_context_t *ctp, io_devctl_t *msg, void *ocb)
{
    return control_node(ctp, msg, ocb);
}

static int register_event(unsigned flag, int code, struct sigevent *event)
{
    SIGEV_PULSE_INIT(event, coid, 20, code, 0);
    SIGEV_MAKE_UPDATEABLE(event);
    if (MsgRegisterEvent(event, SYSMGR_COID) != 0) return -1;
    return procmgr_event_notify_add(flag, event);
}

int main(int argc, char **argv)
{
    const char *paths[] = {"/dev/canopy/status", "/dev/canopy/incidents/latest", "/dev/canopy/incidents/1"};
    if (argc != 2 || argv[1][0] != '/' || !strrchr(argv[1], '/') ||
        strcmp(strrchr(argv[1], '/') + 1, "dev-can-linux")) {
        fputs("usage: canopy-bbox /absolute/path/to/dev-can-linux\n", stderr);
        return 2;
    }
    driver_path = argv[1];
    slog2_buffer_set_config_t cfg = {0};
    cfg.buffer_set_name = "canopy-bbox";
    cfg.num_buffers = 1;
    cfg.verbosity_level = SLOG2_INFO;
    cfg.buffer_config[0].buffer_name = "phases";
    cfg.buffer_config[0].num_pages = 4;
    if (slog2_register(&cfg, &logbuf, 0) == -1) goto fail;
    channel = ChannelCreate(_NTO_CHF_PRIVATE);
    if (channel == -1) goto fail;
    coid = ConnectAttach(0, 0, channel, _NTO_SIDE_CHANNEL, 0);
    if (coid == -1) goto fail;
    struct sigevent died, created, tick;
    if (register_event(PROCMGR_EVENT_PROCESS_DEATH, DIED, &died) == -1 ||
        register_event(PROCMGR_EVENT_PROCESS_CREATE, CREATED, &created) == -1) goto fail;
    SIGEV_PULSE_INIT(&tick, coid, 20, TICK, 0);
    timer_t timer;
    const struct itimerspec interval = {{0, 2000000}, {0, 2000000}};
    if (timer_create(CLOCK_MONOTONIC, &tick, &timer) == -1 ||
        timer_settime(timer, 0, &interval, NULL) == -1) goto fail;
    pthread_attr_t pa;
    pthread_t tid;
    struct sched_param priority = {.sched_priority = 20};
    pthread_mutexattr_t ma;
    int rc;
    /* Replace initial mutex before any thread uses it; avoid FIFO priority inversion. */
    pthread_mutex_destroy(&lock);
    if ((rc = pthread_mutexattr_init(&ma)) ||
        (rc = pthread_mutexattr_setprotocol(&ma, PTHREAD_PRIO_INHERIT)) ||
        (rc = pthread_mutex_init(&lock, &ma)) ||
        (rc = pthread_attr_init(&pa)) ||
        (rc = pthread_attr_setinheritsched(&pa, PTHREAD_EXPLICIT_SCHED)) ||
        (rc = pthread_attr_setschedpolicy(&pa, SCHED_FIFO)) ||
        (rc = pthread_attr_setschedparam(&pa, &priority)) ||
        (rc = pthread_create(&tid, &pa, worker, NULL))) {
        errno = rc;
        goto fail;
    }
    dispatch_t *dpp = dispatch_create();
    resmgr_attr_t ra = {0};
    resmgr_connect_funcs_t connect;
    resmgr_io_funcs_t io;
    if (!dpp) goto fail;
    ra.nparts_max = 1;
    ra.msg_max_size = 2048;
    iofunc_func_init(_RESMGR_CONNECT_NFUNCS, &connect, _RESMGR_IO_NFUNCS, &io);
    io.read = read_handler;
    io.devctl = devctl_handler;
    for (unsigned i = 0; i < 3; ++i) {
        iofunc_attr_init(&attrs[i], S_IFREG | (i == 0 ? 0600 : 0400), NULL, NULL);
        if (resmgr_attach(dpp, &ra, paths[i], _FTYPE_ANY, 0, &connect, &io, &attrs[i]) == -1) goto fail;
    }
    dispatch_context_t *context = dispatch_context_alloc(dpp);
    if (!context) goto fail;
    puts("CANOPY_BBOX_READY");
    fflush(stdout);
    while ((context = dispatch_block(context)) != NULL) dispatch_handler(context);
fail:
    perror("canopy-bbox");
    return 1;
}
