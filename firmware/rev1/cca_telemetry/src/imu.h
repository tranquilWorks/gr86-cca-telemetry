#pragma once
class Print;
namespace imu {
void begin();
void service();
void printStatus(Print& output);
}
