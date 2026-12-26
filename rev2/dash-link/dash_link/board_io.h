#pragma once
#include "link.h"

namespace panel {
void beginTouch();
int touchReport();  // -1 = no new report, -2 = I/O error.
bool beginScreen();
void show(const dashlink::Snapshot& state);
}
void wiredSetup();
void wiredLoop();
