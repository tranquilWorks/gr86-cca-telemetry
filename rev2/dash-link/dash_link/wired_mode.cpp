// Build the issued wired application as the Phone mode entry point.
// The build stages the original sketch and its codec from the repository.
#include <Arduino.h>
#define setup wiredSetup
#define loop wiredLoop
#include "issued_wired.inc"
#undef loop
#undef setup
