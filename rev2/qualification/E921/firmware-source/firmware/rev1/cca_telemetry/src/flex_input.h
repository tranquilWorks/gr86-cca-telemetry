#pragma once
class Print;
namespace flex_input {
bool setEnabled(bool enabled);
void service();
void printStatus(Print& output);
}
