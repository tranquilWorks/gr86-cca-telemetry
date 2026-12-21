#pragma once
#include <cstdint>
class Print;

namespace can2 {
void begin();
void service(uint32_t now);
enum class ListenProfile { raw, gjpGen2v334 };
bool requestListen(bool enable, ListenProfile profile = ListenProfile::raw);
bool requestDisplay(bool enable);
bool displayPowerFault();
void printStatus(Print& out);
}
