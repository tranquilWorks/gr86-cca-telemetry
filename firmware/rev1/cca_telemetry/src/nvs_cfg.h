#pragma once

extern bool nvsWriteInProgress;

class ScopedNvsWrite {
 public:
  ScopedNvsWrite();
  ~ScopedNvsWrite();
};


