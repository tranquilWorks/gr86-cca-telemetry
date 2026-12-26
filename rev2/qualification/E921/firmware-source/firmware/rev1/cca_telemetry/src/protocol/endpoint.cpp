#include "endpoint.h"
#include "live.h"
#include <algorithm>
#include <cstring>
#include <iterator>

namespace wired {
void Endpoint::attach() {
  count_ = cursor_ = period_ = replyType_ = 0;
  lastOil_=0;
  helloAt_ = monitorAt_ = samplesAt_ = 0;
  if (display_) {
    const uint16_t defaults[] = {REV1_CH_OIL_PRESSURE, REV1_CH_GPS_SPEED, REV1_CH_SENSOR_EXC_V, REV1_CH_UPTIME};
    std::copy(std::begin(defaults), std::end(defaults), ids_);
    count_ = sizeof(defaults) / sizeof(defaults[0]);
    period_ = 50;
  }
}

uint16_t Endpoint::subscribe(const uint8_t* b, uint16_t n) {
  if (n < 4) return REV1_ACK_BAD_REQUEST;
  const uint16_t period = rev1_get_u16(b), count = rev1_get_u16(b+2);
  if (count > REV1_MAX_SUBSCRIPTION_CHANNELS || n != 4u + 2u*count) return REV1_ACK_BAD_REQUEST;
  if (period || count) {
    if (period < 20 || period > 5000 || !count) return REV1_ACK_RANGE;
    // Keep 45% of the display wire time for polls, replies, state and jitter.
    const unsigned frames = (count + REV1_MAX_SAMPLES - 1) / REV1_MAX_SAMPLES;
    const unsigned maxBytes = 12u*count + 31u*frames;
    if (display_ && maxBytes*40u > period*550u) return REV1_ACK_RANGE;
  }
  for (unsigned i=0; i<count; ++i) {
    const uint16_t id = rev1_get_u16(b+4+2*i);
    if (!supported(id)) return REV1_ACK_UNSUPPORTED;
    for (unsigned j=0; j<i; ++j) if (id == rev1_get_u16(b+4+2*j)) return REV1_ACK_BAD_REQUEST;
  }
  for (unsigned i=0; i<count; ++i) ids_[i] = rev1_get_u16(b+4+2*i);
  lastOil_=0;
  period_ = period; count_ = count; cursor_ = 0; samplesAt_ = 0;
  return REV1_ACK_OK;
}

uint16_t Endpoint::page(const uint8_t* b, uint16_t n) {
  if (n != 4) return REV1_ACK_BAD_REQUEST;
  const uint16_t start = rev1_get_u16(b), requested = rev1_get_u16(b+2);
  size_t total;
  const Channel* list = catalog(total);
  if (!requested || requested > REV1_MAX_CATALOG_ENTRIES || start >= total) return REV1_ACK_RANGE;
  const uint16_t size = std::min<size_t>(requested, total - start);
  rev1_put_u16(reply_,REV1_SCHEMA_REVISION); rev1_put_u16(reply_+2,total);
  rev1_put_u16(reply_+4,start); rev1_put_u16(reply_+6,size);
  for (unsigned i=0; i<size; ++i) {
    const auto& c = list[start+i];
    uint8_t* dst = reply_+8+24*i;
    rev1_put_u16(dst,c.id); dst[2]=REV1_ENCODING_INT32; dst[3]=c.unit;
    dst[4]=static_cast<uint8_t>(c.exponent); dst[5]=c.source;
    rev1_put_u16(dst+6,0);  // No bench-qualified source period yet.
    std::memset(dst+8,0,16); std::memcpy(dst+8,c.name,std::strlen(c.name));
  }
  replyType_ = REV1_CHANNEL_CATALOG; replyLength_ = 8+24*size;
  return REV1_ACK_OK;
}

void Endpoint::command(const FrameView& req, const State& state) {
  if (req.type != REV1_COMMAND || req.flags != REV1_FLAG_REQUEST_REPLY || req.length < 8) return;
  if (replyPending()) { ++drops_; return; }
  const uint32_t requestId = rev1_get_u32(req.payload);
  const uint16_t op = rev1_get_u16(req.payload+4), n = rev1_get_u16(req.payload+6);
  uint16_t result = REV1_ACK_BAD_REQUEST;
  if (n == req.length-8) {
    const uint8_t* body = req.payload+8;
    if (op == REV1_GET_CATALOG) result = page(body,n);
    else if (op == REV1_SUBSCRIBE) result = subscribe(body,n);
    else if (op == REV1_GET_STATUS && !n) {
      if (state.status) {
        std::memcpy(reply_,state.status,20); replyType_ = REV1_STATUS; replyLength_ = 20;
        return;
      }
      result = REV1_ACK_BUSY;
    } else if (op != REV1_GET_STATUS) result = REV1_ACK_UNSUPPORTED;
  }
  if (replyPending()) return;
  rev1_put_u32(reply_,requestId); rev1_put_u16(reply_+4,op); rev1_put_u16(reply_+6,result);
  rev1_put_u16(reply_+8,0); rev1_put_u16(reply_+10,0);
  replyType_ = REV1_ACK; replyLength_ = 12;
}

bool Endpoint::frame(uint8_t type, uint16_t flags, uint64_t t, const uint8_t* payload, uint16_t length, Packet& out) {
  return encode(out,{type,flags,sequence_++,t,payload,length});
}

bool Endpoint::next(uint64_t t, const State& state, Packet& out) {
  if (t >= helloAt_) {
    uint8_t hello[16]; rev1_put_u64(hello,state.bootId); rev1_put_u32(hello+8,REV1_SCHEMA_ID);
    rev1_put_u16(hello+12,REV1_SCHEMA_REVISION); rev1_put_u16(hello+14,state.capabilities);
    helloAt_ = t+1000000;
    return frame(REV1_HELLO,0,t,hello,sizeof(hello),out);
  }
  if (replyPending()) {
    const auto type = replyType_; replyType_ = 0;
    return frame(type,REV1_FLAG_RESPONSE,t,reply_,replyLength_,out);
  }
  if (state.storage && (state.storage[1]!=lastStorage_ || t>=storageAt_)) {
    lastStorage_=state.storage[1];storageAt_=t+1000000;
    return frame(0x30,0,t,state.storage,32,out);
  }
  if (state.monitor && t >= monitorAt_) {
    monitorAt_ = t+250000;
    return frame(REV1_MONITOR_LAP,0,t,state.monitor,28,out);
  }
  if (!count_ || (!cursor_ && t < samplesAt_)) return false;
  if (!cursor_) {
    // Only defer a fresh repeat with unchanged values, quality and validity.
    // New alarms and loss indications bypass the delay, regardless of ID order.
    if (display_ && period_<=35) {
      bool changed=false;
      uint64_t oil=0;
      for (size_t i=0;i<count_;++i) {
        uint8_t stamp[12];
        sample(ids_[i],t,stamp);
        changed |= std::memcmp(previous_[i],stamp+2,6)!=0;
        std::memcpy(previous_[i],stamp+2,6);
        if (ids_[i]==REV1_CH_OIL_PRESSURE && stamp[2]==REV1_VALID) {
          const auto age=rev1_get_u32(stamp+8);
          if (age<25000 && age<=t) oil=t-age;
        }
      }
      if (oil && oil==lastOil_ && !changed) return false;
      lastOil_=oil;
    }
    const uint64_t period = static_cast<uint64_t>(period_) * 1000;
    // Keep the display cadence on its original phase despite service jitter.
    // Skip missed slots after stalls, never send a backlog of batches.
    if (!display_ || !samplesAt_) samplesAt_ = t + period;
    else samplesAt_ += ((t - samplesAt_) / period + 1) * period;
  }
  uint8_t payload[REV1_MAX_PAYLOAD]; const size_t count = std::min<size_t>(REV1_MAX_SAMPLES,count_-cursor_);
  rev1_put_u16(payload,count); rev1_put_u16(payload+2,0);
  for (size_t i=0; i<count; ++i) sample(ids_[cursor_++],t,payload+4+12*i);
  if (cursor_ == count_) cursor_=0;
  return frame(REV1_SAMPLE_BATCH,0,t,payload,4+12*count,out);
}

bool Endpoint::poll(uint32_t id, uint64_t t, Packet& out) {
  if (!display_) return false;
  uint8_t payload[16]{};
  rev1_put_u32(payload,id); rev1_put_u16(payload+4,REV1_POLL); rev1_put_u16(payload+6,8);
  rev1_put_u32(payload+8,12000); rev1_put_u16(payload+12,REV1_MAX_WIRE_FRAME);
  return frame(REV1_COMMAND,REV1_FLAG_REQUEST_REPLY,t,payload,sizeof(payload),out);
}
}
