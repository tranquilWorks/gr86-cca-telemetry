#include "flex_input.h"
#include "edge_queue.h"
#include "board.h"
#include "recording/recorder.h"
#include <Arduino.h>
#include <esp_timer.h>
#include <soc/gpio_reg.h>
#include <soc/soc.h>

namespace flex_input {
namespace {
EdgeQueue queue;
portMUX_TYPE lock=portMUX_INITIALIZER_UNLOCKED;
bool active=false;
void ARDUINO_ISR_ATTR onEdge() {
  portENTER_CRITICAL_ISR(&lock);
  const uint64_t arrival=esp_timer_get_time();
  const bool level=(REG_READ(GPIO_IN_REG)&(1u<<board::flexFrequency))!=0;
  queue.push(arrival,level);
  portEXIT_CRITICAL_ISR(&lock);
}

// The acquisition loop owns active and the recorder producer. The IRQ never
// allocates a record or touches SD. One stopped generation can emit at most one GX1.
void publishStoppedLoss() {
  StoppedLoss loss;
  portENTER_CRITICAL(&lock);
  const bool pending = queue.takeStoppedLoss(loss);
  portEXIT_CRITICAL(&lock);
  if (pending) recording::capture(recording::flexStoppedLossRecord(loss));
}
}

bool setEnabled(bool enabled) {
  if (active==enabled) return true;
  if (!enabled) {
    detachInterrupt(board::flexFrequency);
    active=false;
    publishStoppedLoss();
    return true;
  }
  portENTER_CRITICAL(&lock);
  const bool empty=queue.pending()==0;
  if (empty) queue.arm();
  portEXIT_CRITICAL(&lock);
  if (!empty) return false;  // Finish the previous generation first.
  pinMode(board::flexFrequency,INPUT);
  attachInterrupt(board::flexFrequency,onEdge,CHANGE);
  active=true;
  return true;
}

void service() {
  for (unsigned i=0;i<12;++i) {
    Edge e;
    StoppedLoss loss;
    portENTER_CRITICAL(&lock);
    const bool received=queue.pop(e);
    const bool closed = received && !active && queue.takeStoppedLoss(loss);
    portEXIT_CRITICAL(&lock);
    if (!received) break;
    recording::capture(recording::flexEdgeRecord(e));
    if (closed) recording::capture(recording::flexStoppedLossRecord(loss));
  }
}

void printStatus(Print& out) {
  portENTER_CRITICAL(&lock);
  const auto observed=queue.observed(),dropped=queue.dropped();
  const auto pending=queue.pending();
  portEXIT_CRITICAL(&lock);
  out.printf("Flex raw GPIO capture=%s observed=%lu pending=%u total_ISR_drops=%lu\n",
             active?"on":"off",(unsigned long)observed,pending,(unsigned long)dropped);
}
}
