#pragma once
#include "link.h"
#include "phone_monitor.h"

namespace panel {
void beginTouch();
int touchReport();  // -1 = no new report, -2 = I/O error.
bool beginScreen();
void show(const dashlink::Snapshot& state);
void showMonitor(const phone_monitor::Lines& lines);
}
void wiredSetup();
void wiredLoop();

namespace route_io {
void begin(dashlink::Mode mode, bool prefsReady);
void service();
void draw(uint64_t now, bool screenReady, bool log);
void command(const char* line);
void mark(bool replace);
void clear();
}
