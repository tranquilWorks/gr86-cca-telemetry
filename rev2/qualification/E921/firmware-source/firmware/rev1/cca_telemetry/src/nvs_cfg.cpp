#include "nvs_cfg.h"

bool nvsWriteInProgress = false;

ScopedNvsWrite::ScopedNvsWrite()  { nvsWriteInProgress = true; }
ScopedNvsWrite::~ScopedNvsWrite() { nvsWriteInProgress = false; }
