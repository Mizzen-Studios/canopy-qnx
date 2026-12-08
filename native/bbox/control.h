#ifndef CANOPY_BBOX_CONTROL_H
#define CANOPY_BBOX_CONTROL_H
#include <devctl.h>
#define BBOX_ARM __DIOF(_DCMD_MISC, 0x71, int)
#define BBOX_CLEAR __DION(_DCMD_MISC, 0x72)
#endif
