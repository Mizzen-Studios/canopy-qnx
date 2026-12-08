#include "bbox.h"
#include <assert.h>
#include <stdio.h>
static struct bbox b;
static char json[BBOX_JSON];

int main(void)
{
    bbox_arm(&b, 100);
    bbox_death(&b, 222, 1);
    assert(b.phase == BBOX_ARMED);
    for (unsigned i = 0; i < 1100; ++i) bbox_echo(&b, i, i*5000, i*5000+1000);
    assert(b.count == BBOX_RING);
    bbox_death(&b, 100, 5500000);
    bbox_echo(&b, 1100, 5501000, 5502000);
    assert(b.phase == BBOX_DEAD && b.last_seq == 1099);
    bbox_replacement(&b, 101, 5510000);
    bbox_echo(&b, 1103, 5519000, 5520000);
    assert(b.phase == BBOX_DONE);
    assert(bbox_json(&b, json, 20, "HOST_SYNTHETIC") < 0);
    assert(bbox_json(&b, json, sizeof(json), "HOST_SYNTHETIC") > 0);
    fputs(json, stdout);
    bbox_arm(&b, 100);
    bbox_death(&b, 100, 1);
    assert(b.phase == BBOX_INVALID);
    bbox_arm(&b, 100);
    bbox_echo(&b, 1, 1000, 2000);
    bbox_death(&b, 100, 3000);
    bbox_replacement(&b, 101, 4000);
    bbox_death(&b, 101, 5000);
    assert(b.phase == BBOX_INVALID);
}
