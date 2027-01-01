#pragma once
#include <cstdint>

namespace dashlink {
struct Fix {
    uint64_t sourceUs = 0;
    int32_t latitude = 0, longitude = 0, speedMm = 0;
};

// Store a finite gate as two actual positions (the centre and an earlier approach).
struct Gate {
    int32_t lat, lon, fromLat, fromLon;
    bool valid() const;
};

class LapTimer {
public:
    bool restore(const Gate& gate);
    bool mark(uint64_t now);
    void loseFix(const char* reason = "fix");
    const char* lastLoss = "none";
    unsigned interrupted = 0;
    uint64_t maxArrivalMs = 0, maxSourceUs = 0;
    void clear();
    void receive(const Fix& fix, uint64_t now);
    bool fresh(uint64_t now) const;
    const Gate& gate() const { return gate_; }
    void applySavedMark(const LapTimer& marked, uint64_t now);
    bool marked() const { return marked_; }
    unsigned lap() const { return start_ ? completed_+1 : 0; }
    uint32_t currentMs() const;
    uint32_t lastMs() const { return last_; }
    uint32_t bestMs() const { return best_; }
    bool haveDelta() const { return completed_ >= 2; }
    int32_t deltaMs() const { return delta_; }
private:
    void cross(uint64_t at);
    Gate gate_{};
    Fix lastFix_{}, approach_{}, heading_{};
    bool marked_ = false, armed_ = false, away_ = false;
    uint64_t received_ = 0, start_ = 0;
    unsigned completed_ = 0;
    uint32_t last_ = 0, best_ = 0;
    int32_t delta_ = 0;
};
}  // namespace dashlink
