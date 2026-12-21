#pragma once
#include <cstdint>
class Print;
namespace wired {
void beginPorts();
uint64_t bootIdentity();
void servicePorts(const uint8_t (&monitor)[28], uint16_t health, uint32_t canLoss,uint32_t restartCount);
void printPorts(Print& out);
}
