#include "../cca_telemetry/src/edge_queue.h"
#include <cassert>
int main() {
  flex_input::EdgeQueue q;
  flex_input::Edge e;
  q.arm();
  const uint64_t start=UINT32_MAX-123u;
  for (unsigned i=0;i<67;++i) q.push(start+50*i,i%2);
  assert(q.dropped()==3 && q.pending()==64 && q.observed()==67);
  for (unsigned i=0;i<64;++i) {
    assert(q.pop(e));
    assert(e.ordinal==i && e.priorUs==(i?50:UINT32_MAX) && e.level==bool(i%2));
    assert(e.generation==1 && !e.droppedBefore && e.timeUs==start+50*i);
  }
  q.push(start+67*50,true);assert(q.pop(e) && e.ordinal==67 && e.priorUs==50 && e.droppedBefore==3);
  q.push(start+67*50+UINT32_MAX,false);assert(q.pop(e) && e.priorUs==UINT32_MAX);
  q.arm();q.push(17,false);assert(q.pop(e) && e.ordinal==0 && e.generation==2 && e.priorUs==UINT32_MAX && !e.droppedBefore);
  for (unsigned i=0;i<70000;++i) q.push(20+i,i%2);
  assert(q.pop(e));q.push(70100,true);
  while (q.pending()>1) assert(q.pop(e));
  assert(q.pop(e) && e.droppedBefore==UINT16_MAX && !q.pop(e));
  flex_input::StoppedLoss loss;
  assert(!q.takeStoppedLoss(loss)); // Already reported in the last accepted edge.
  q.arm();
  for (unsigned i=0; i<70000; ++i) q.push(start+i, i%2);
  assert(!q.takeStoppedLoss(loss));
  for (unsigned i=0; i<64; ++i) assert(q.pop(e));
  assert(q.takeStoppedLoss(loss));
  assert(loss.count==69936 && loss.nextOrdinal==70000 && loss.generation==3);
  assert(loss.lastObservedUs==start+69999 && !q.takeStoppedLoss(loss));
  q.arm();
  assert(!q.takeStoppedLoss(loss));
}
