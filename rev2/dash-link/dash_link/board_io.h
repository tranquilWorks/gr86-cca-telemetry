#pragma once
#include "link.h"
#include "pace.h"

namespace panel {
void beginTouch();
int touchReport();  // -1 = no new report, -2 = I/O error.
bool beginScreen();
uint32_t refreshCount();
void show(const dashlink::Snapshot& state);
void showPace(const pace::View& view, const phone_monitor::Lines& diagnostic);
void paceStatus();
void screenshot(const char* request);
void captureStep();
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
