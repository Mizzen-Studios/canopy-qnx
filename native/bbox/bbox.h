#ifndef CANOPY_BBOX_H
#define CANOPY_BBOX_H
#include <stddef.h>
#include <stdint.h>

#define BBOX_RING 2048u
#define BBOX_JSON 262144u
enum bbox_phase { BBOX_IDLE, BBOX_ARMED, BBOX_DEAD, BBOX_REPLACED, BBOX_DONE, BBOX_INVALID };
struct bbox_frame { uint64_t ns; uint32_t seq; int tx; };
struct bbox {
    enum bbox_phase phase;
    unsigned head, count;
    int dead_pid, new_pid, have_last;
    uint32_t last_seq, first_seq;
    uint64_t death, create, first, last, last_tx;
    struct bbox_frame ring[BBOX_RING], finish[2];
};
void bbox_arm(struct bbox *, int);
void bbox_echo(struct bbox *, uint32_t, uint64_t, uint64_t);
void bbox_death(struct bbox *, int, uint64_t);
void bbox_replacement(struct bbox *, int, uint64_t);
int bbox_json(const struct bbox *, char *, size_t, const char *);
#endif
