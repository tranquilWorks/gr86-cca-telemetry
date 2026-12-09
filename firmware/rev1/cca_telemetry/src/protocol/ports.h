#pragma once
#include <cstdint>
class Print;
namespace wired {
void beginPorts();
void servicePorts(const uint8_t (&monitor)[28], uint16_t health, uint32_t canLoss);
void printPorts(Print& out);
}
