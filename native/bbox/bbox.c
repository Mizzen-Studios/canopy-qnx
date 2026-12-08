#include "bbox.h"
#include <inttypes.h>
#include <stdio.h>
#include <string.h>

void bbox_arm(struct bbox *b, int pid)
{
    memset(b, 0, sizeof(*b));
    b->phase = pid > 0 ? BBOX_ARMED : BBOX_INVALID;
    b->dead_pid = pid;
}

static void push(struct bbox *b, struct bbox_frame f)
{
    b->ring[b->head] = f;
    b->head = (b->head + 1) % BBOX_RING;
    if (b->count < BBOX_RING) ++b->count;
}

void bbox_echo(struct bbox *b, uint32_t seq, uint64_t rx, uint64_t tx)
{
    if (b->phase != BBOX_ARMED && b->phase != BBOX_REPLACED) return;
    if (rx > tx || (b->have_last && (seq <= b->last_seq || rx < b->last_tx))) {
        b->phase = BBOX_INVALID;
        return;
    }
    struct bbox_frame r = {rx, seq, 0}, t = {tx, seq, 1};
    if (b->phase == BBOX_ARMED) {
        push(b, r);
        push(b, t);
        b->last_seq = seq;
        b->last_tx = tx;
        b->last = rx;
        b->have_last = 1;
    } else {
        if (rx < b->create || seq - b->last_seq > BBOX_RING ||
            tx - rx > UINT64_C(1000000000)) {
            b->phase = BBOX_INVALID;
            return;
        }
        b->finish[0] = r;
        b->finish[1] = t;
        b->first = rx;
        b->first_seq = seq;
        b->phase = BBOX_DONE;
    }
}

void bbox_death(struct bbox *b, int pid, uint64_t ns)
{
    if (b->phase == BBOX_ARMED && pid == b->dead_pid) {
        b->death = ns;
        b->phase = b->have_last && b->last_tx / 1000 < ns / 1000 ? BBOX_DEAD : BBOX_INVALID;
    } else if (b->phase == BBOX_REPLACED && pid == b->new_pid) {
        b->phase = BBOX_INVALID;
    }
}

void bbox_replacement(struct bbox *b, int pid, uint64_t ns)
{
    if (b->phase != BBOX_DEAD) return;
    if (pid <= 0 || pid == b->dead_pid || ns < b->death) {
        b->phase = BBOX_INVALID;
        return;
    }
    b->new_pid = pid;
    b->create = ns;
    b->phase = BBOX_REPLACED;
}

int bbox_json(const struct bbox *b, char *p, size_t cap, const char *origin)
{
    if (b->phase != BBOX_DONE || (strcmp(origin,"QNX") && strcmp(origin,"HOST_SYNTHETIC"))) return -1;
    unsigned base = (b->head + BBOX_RING - b->count) % BBOX_RING;
    uint64_t zero = b->ring[base].ns / 1000;
    size_t out = 0;
#define WRITE(...) do { \
    int n = snprintf(p + out, cap - out, __VA_ARGS__); \
    if (n < 0 || (size_t)n >= cap - out) return -1; \
    out += (size_t)n; \
} while (0)
    WRITE("{\"schema\":\"canopy.incident/3\",\"profile\":\"bbox/1\",\"origin\":\"%s\","
          "\"incident\":1,\"dead_pid\":%d,\"new_pid\":%d,\"t_kill\":%" PRIu64
          ",\"t_respawn\":%" PRIu64 ",\"t_first_frame_after\":%" PRIu64
          ",\"blackout_us\":%" PRIu64 ",\"last_seq\":%" PRIu32 ",\"first_seq\":%" PRIu32
          ",\"missing_seq\":[", origin, b->dead_pid, b->new_pid,
          b->death/1000-zero, b->create/1000-zero, b->first/1000-zero,
          b->first/1000-b->last/1000, b->last_seq, b->first_seq);
    for (uint32_t seq = b->last_seq + 1; seq < b->first_seq; ++seq)
        WRITE("%s%" PRIu32, seq == b->last_seq + 1 ? "" : ",", seq);
    WRITE("],\"frames\":[");
    for (unsigned i = 0; i < b->count + 2; ++i) {
        const struct bbox_frame *f = i < b->count ? &b->ring[(base+i)%BBOX_RING] : &b->finish[i-b->count];
        WRITE("%s{\"direction\":\"%s\",\"us\":%" PRIu64 ",\"data\":\"%02x%02x%02x%02x\"}",
            i ? "," : "", f->tx ? "TX" : "RX", f->ns/1000-zero, (unsigned)(f->seq&255),
            (unsigned)((f->seq>>8)&255), (unsigned)((f->seq>>16)&255), (unsigned)(f->seq>>24));
    }
    WRITE("]}\n");
#undef WRITE
    return (int)out;
}
