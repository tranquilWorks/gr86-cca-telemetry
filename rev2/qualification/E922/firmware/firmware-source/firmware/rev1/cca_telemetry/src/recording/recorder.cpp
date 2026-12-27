#include "recorder.h"
#include "can_record.h"
#include "calibration_record.h"
#include "../board.h"

#include <atomic>
#include <algorithm>
#include <cerrno>
#include <esp_random.h>
#include <esp_heap_caps.h>
#include <esp_timer.h>
#include <esp_vfs_fat.h>
#include <fcntl.h>
#include <freertos/queue.h>
#include <unistd.h>
#include <dirent.h>
#include <sys/stat.h>
#include <cstring>
#include <cstdio>

#include "media_gate.h"

namespace recording {
namespace {
struct Pending {
  Record sample;
  uint32_t session;
};
// Keep scheduler metadata and the SDMMC write batch in internal RAM. Only
// normal task-context producers/consumer access the PSRAM record storage.
constexpr unsigned largeDepth = 16384, fallbackDepth = 256;
StaticQueue_t queueControl;
uint8_t* externalQueueStorage = nullptr;
unsigned queueDepth = 0;
QueueHandle_t queue = nullptr;
std::atomic<uint32_t> session{0}, writeErrors{0}, recordsWritten{0}, abandoned{0};
constexpr uint8_t probing = 0xff;
std::atomic<uint8_t> cardState{probing};
std::atomic<uint32_t> interruptedInsertions{0};
constexpr uint32_t socketDischargeMs = 150;
constexpr uint32_t mediaRetryBackoffMs = 500;
std::atomic<uint32_t> seatedRetries{0};
std::atomic<int> lastMediaError{0};
constexpr unsigned normalClockKHz = 20000, recoveryClockKHz = 10000;
std::atomic<unsigned> lastMountClockKHz{0};
std::atomic<uint32_t> mountFailures{0}, slowerMountAttempts{0};
// The SD worker is the sole writer. UART can observe these boot maxima.
std::atomic<uint32_t> maxWriteUs{0}, maxSyncUs{0};
// Single writer. Publish boot-relative milestones without logging in the
// timing path. Saturation explicitly fails the five-second startup gate.
std::atomic<uint32_t> workerUs{0},enableUs{0},cardUs{0},dataUs{0},healthyUs{0};
uint32_t bootStamp() {
  return static_cast<uint32_t>(std::min<int64_t>(esp_timer_get_time(),UINT32_MAX));
}
// Preserve every startup attempt up to capacity. Later attempts increment
// the count so an incomplete capture can never be mistaken for complete.
struct Attempt {
  std::atomic<uint32_t> detect{}, enable{}, access{}, mounted{}, data{}, sync{};
};
constexpr unsigned maxAttempts=8;
Attempt attempts[maxAttempts];
std::atomic<unsigned> attemptCount{0};
Attempt* activeAttempt=nullptr; // worker only
void observeLatency(std::atomic<uint32_t>& maximum, int64_t started) {
  const uint32_t elapsed = static_cast<uint32_t>(std::min<int64_t>(esp_timer_get_time() - started, UINT32_MAX));
  if (elapsed > maximum.load(std::memory_order_relaxed))
    maximum.store(elapsed, std::memory_order_relaxed);
}

std::atomic<uint32_t> synced{0}, advanced{0}, checkedSpace{0};
std::atomic<bool> hasSync{false}, hasProgress{false}, recovering{false};
uint32_t activeSession() {
  const auto id=session.load();
  return id && media::valid()?id:0;
}
// Boot and recovered-session evidence answer different questions. Publish a
// full-width boot clock for every mount, even after the startup trace fills
// or the first 32-bit microsecond counter saturates.
struct SyncMark {
  uint32_t generation;
  uint64_t first;
};
SyncMark sessionMark{};
#ifdef GR86_E9
portMUX_TYPE markLock=portMUX_INITIALIZER_UNLOCKED;
#endif
void publishMark(uint32_t id,uint64_t stamp) {
#ifdef GR86_E9
  portENTER_CRITICAL(&markLock);
#endif
  sessionMark={id,stamp};
#ifdef GR86_E9
  portEXIT_CRITICAL(&markLock);
#endif
}
SyncMark activeMark() {
#ifdef GR86_E9
  portENTER_CRITICAL(&markLock);
#endif
  const auto result=sessionMark;
#ifdef GR86_E9
  portEXIT_CRITICAL(&markLock);
#endif
  return result.generation==activeSession()?result:SyncMark{};
}

// The worker counts only complete telemetry batches here. A failed batch
// goes to abandoned instead. An unconfirmed tail may be readable later, but
// it cannot yet be credited as durable to either status consumer.
uint32_t awaitingSync=0;
std::atomic<uint32_t> unconfirmed{0};
std::atomic<bool> admissionStarted{false};
// Worker only. Preserve an error as soon as the operation has returned and
// its post-call power/contact check passes. A later edge (even during a timer
// read) cannot turn that observation into an interrupted operation. A hard
// failure in teardown takes precedence over a previous timeout.
bool retryable(int code) { return code==ETIMEDOUT || code==EAGAIN; }
int confirmedFailure=0;
void confirmFailure(int code) {
  if (!code) code=EIO;
  if (!confirmedFailure || (retryable(confirmedFailure) && !retryable(code)))
    confirmedFailure=code;
}
int syncFile(int fd) {
  if(!media::valid()){errno=EIO;return -1;}
  const int64_t started = esp_timer_get_time();
  errno=0;
  const int result = fsync(fd);
  const int saved = errno;
  const bool completed=media::valid();
  if (completed && result) confirmFailure(saved);
  observeLatency(maxSyncUs, started);
  if(!completed || !media::valid()){errno=EIO;return -1;}
  if (!result && awaitingSync && session.load()) {
    const auto stamp=static_cast<uint64_t>(esp_timer_get_time());
    const auto bounded=static_cast<uint32_t>(std::min<uint64_t>(stamp,UINT32_MAX));
    if(!media::valid()){errno=EIO;return -1;}
    awaitingSync=0;
    if (!sessionMark.first) publishMark(session.load(),stamp);
    if (activeAttempt && activeAttempt->data.load() && !activeAttempt->sync.load())
      activeAttempt->sync.store(bounded);
    if (!healthyUs.load() && dataUs.load()) healthyUs.store(bounded);
    synced.store(millis());
    hasSync.store(true);
  }
  errno = saved;
  return result;
}
std::atomic<uint32_t> freeKiB{UINT32_MAX};
// Acquisition owns these per-boot, modulo-2^32 counters. Count records,
// not groups. Keep the existing all-offline diagnostic for SHOW STATS.
uint32_t sequence = 0, offline = 0, offlineAfterStart = 0, overflow = 0;
// A single acquisition producer owns submissions. A worker retiring this
// generation waits for any in-progress send before draining the queue.
// Never hold a spinlock across a FreeRTOS call.
std::atomic<uint32_t> submitting{0};
struct Admission {
  uint32_t id;
  bool started;
};
Admission admission() {
  // The latch is permanent. Once set, an invalid or changing lease is
  // always accountable, including while a later mount is being published.
  if (admissionStarted.load()) return {activeSession(),true};
  // Take a coherent first publication snapshot. A producer preempted after
  // this snapshot cannot turn a pre-admission event into a warning, or lose
  // one on a PG/contact edge between generation and latch publication.
#ifdef GR86_E9
  portENTER_CRITICAL(&markLock);
#endif
  const auto observed=session.load();
  const bool started=admissionStarted.load();
#ifdef GR86_E9
  portEXIT_CRITICAL(&markLock);
#endif
  return {observed && media::valid()?observed:0,started};
}

#ifdef GR86_E9
#define GR86_SD_WITHDRAW_CLOCK 1
// Only the worker issues live requests. The startup call must leave all
// three pins disconnected and may run before the matrix is configured.
bool socketRequested=false;
#endif

void isolateSocket() {
#ifdef GR86_E9
  // Take the single-driver CLK back from the stopped host before the
  // socket loses power. Preload the latch, then switch the output matrix.
  // Keep CMD and DAT0 high impedance before withdrawing the request.
  const bool hold=socketRequested &&
      gpio_set_pull_mode(media::clkPin,GPIO_FLOATING)==ESP_OK &&
      gpio_set_level(media::clkPin,0)==ESP_OK &&
      gpio_set_direction(media::clkPin,GPIO_MODE_INPUT_OUTPUT)==ESP_OK;
  if(!hold)
#endif
    pinMode(board::sdClock, INPUT);
  pinMode(board::sdCommand, INPUT);
  pinMode(board::sdData0, INPUT);
  digitalWrite(board::sdEnable, LOW);
#ifdef GR86_E9
  if(socketRequested){
    socketRequested=false;
    if(hold){
      // The gate must already have completed the separate 2.2 us
      // electrical limit. This wait is no extension of that deadline.
      esp_rom_delay_us(10);
      if(gpio_get_level(media::clkPin)!=0)media::usable=false;
      pinMode(board::sdClock, INPUT);
    } else {
      media::usable=false;
    }
  }
#endif
}

void powerOff() {
  media::inhibit();
  isolateSocket();
  media::end();
}

void stopIfHostUnsafe() {
#ifdef GR86_E9
  if(media::usable)return;
  // The old mount or final GPIO state is unknown. A card replacement
  // cannot rebuild the driver. Keep this task dormant until reset and
  // expose a nonrecoverable host error through the existing status.
  recovering.store(false);
  cardState.store(REV1_SD_IO_ERROR);
  hasSync.store(false);
  hasProgress.store(false);
  freeKiB.store(UINT32_MAX);
  ++writeErrors;
  lastMediaError.store(ENOTRECOVERABLE);
  for(;;)delay(1000);
#endif
}

int createFile(uint32_t& family) {
  // FAT 8.3 names. Exclusive creation protects previous sessions after resets.
  for (unsigned attempt = 0; attempt < 8; ++attempt) {
    char path[25];
    family = esp_random();
    snprintf(path, sizeof(path), "/sdcard/%08lX.GR1", (unsigned long)family);
    if(!media::valid()){errno=EIO;return -1;}
    errno=0;
    const int fd = open(path, O_WRONLY | O_CREAT | O_EXCL, 0666);
    if (fd>=0) return fd;
    const int saved=errno;
    if (!media::valid()) {errno=EIO;return -1;}
    if (saved!=EEXIST || attempt==7) {
      confirmFailure(saved);
      errno=saved;
      return -1;
    }
  }
  return -1;
}

bool writeAll(int fd, const void* buffer, size_t remaining) {
  const auto started = esp_timer_get_time();
  const auto* bytes = static_cast<const uint8_t*>(buffer);
  while (remaining) {
    if(!media::valid()){errno=EIO;break;}
    errno=0;
    const ssize_t n = write(fd, bytes, remaining);
    const int saved=errno;
    if(!media::valid()){errno=EIO;break;}
    if (n < 0 && saved == EINTR) continue;
    if (n <= 0) {
      errno=(n<0 && saved)?saved:EIO;
      confirmFailure(errno);
      break;
    }
    bytes += n;
    remaining -= n;
  }
  const int saved = errno;
  observeLatency(maxWriteUs, started);
  errno = saved;
  return remaining == 0;
}

uint32_t initialChainSeed(uint32_t family, uint64_t mountUs) {
  uint8_t context[12];
  rev1_put_u32(context, family);
  rev1_put_u64(context + 4, mountUs);
  return rev1_crc32_ieee(context, sizeof(context));
}

uint64_t deviceId=0,bootToken=0;
uint8_t resetCode=0,familyStart=1;
#ifdef GR86_E9
constexpr unsigned headerSlots=2;
#else
constexpr unsigned headerSlots=1;
#endif
bool writeHeader(int fd, uint64_t mountUs, uint32_t seed,uint32_t family=0,unsigned segment=0) {
#ifdef GR86_SOURCE_ID
  Record header = headerRecord(mountUs, GR86_SOURCE_ID, true);
#else
  Record header = headerRecord(mountUs, 0, false);
#endif
  header[2] = '2';
  rev1_put_u32(header.data() + 4, seed);
  seal(header);
  if(!writeAll(fd,header.data(),header.size()))return false;
  if(headerSlots==2){
    Record id=event('B',resetCode,bootToken);
    rev1_put_u32(id.data()+4,family);
    rev1_put_u64(id.data()+16,deviceId);
    rev1_put_u16(id.data()+24,segment);
    id[26]=segment?3:familyStart;
    seal(id);
    if(!writeAll(fd,id.data(),id.size()))return false;
  }
  return syncFile(fd)==0;
}

void updateFreeSpace() {
  if(!media::valid())return;
  checkedSpace.store(millis());
  uint64_t total = 0, available = 0;
  if (esp_vfs_fat_info("/sdcard", &total, &available) != ESP_OK || available > total)
    freeKiB.store(UINT32_MAX);
  else freeKiB.store(static_cast<uint32_t>(std::min<uint64_t>(UINT32_MAX-1u, available/1024)));
}

// Keep a single mount generation across independently recoverable 8.3 files.
constexpr uint32_t recordsPerSegment = (1u << 30) / sizeof(Record);

bool nextSegment(int& fd, uint32_t family, unsigned segment, uint64_t mountUs, uint32_t seed) {
  if (syncFile(fd) != 0) return false;
  const int old = fd;
  fd = -1;
  errno=0;
  if (close(old) != 0) {
    const int saved=errno;
    if (media::valid()) confirmFailure(saved);
    errno=saved;
    return false;
  }
  if (segment > 0xfff) { confirmFailure(EFBIG); errno=EFBIG; return false; }
  char path[25];
  snprintf(path, sizeof(path), "/sdcard/%08lX.%03X", (unsigned long)family, segment);
  if(!media::valid()){errno=EIO;return false;}
  errno=0;
  fd = open(path, O_WRONLY | O_CREAT | O_EXCL, 0666);
  if (fd<0) {
    const int saved=errno;
    if (media::valid()) confirmFailure(saved);
    errno=saved;
    return false;
  }
  return writeHeader(fd, mountUs, seed,family,segment);
}

// Single producer/consumer handoff. All file operations run on the SD worker.
// Refuse the entire active family including continuations, even during rollover.
struct FileExchange {
 std::atomic<unsigned> phase{0}; // idle, request, response
 uint32_t generation=0;
 uint8_t request[24]{},response[256]{};
 size_t length=0;
 DIR* dir=nullptr;
 // Sample errno before observing the lease. A later power edge must not
 // downgrade an already observed device failure to an interruption.
 static bool completed(bool ok,int code,bool lookup=false){
   if(!media::valid())return false;
   if(ok)return true;
   if(lookup && (code==ENOENT || code==EACCES || code==EISDIR ||
                 code==ENFILE || code==EMFILE || code==ENOMEM))return false;
   confirmFailure(code);
   return false;
 }
 bool closeDirectory(){
   if(!dir)return true;
   DIR* retiring=dir;dir=nullptr;
   errno=0;
   const int rc=closedir(retiring);
   return completed(rc==0,errno);
 }
 static bool legal(const char* name, uint32_t active) {
   if (strlen(name)!=12 || name[8]!='.' || !strcmp(name+9,"000")) return false;
   uint32_t id=0;
   for(int i=0;i<12;i++){
     if(i==8)continue;
     if(i==9 && !strcmp(name+9,"GR1"))break;
     const char* hex="0123456789ABCDEF";
     const char* p=strchr(hex,name[i]);if(!p)return false;
     if(i<8)id=id*16+uint32_t(p-hex);
   }
   return id!=active;
 }
 void handle(uint32_t current,uint32_t active){
   if(phase.load()!=1)return;
   const int saved=errno;
   memset(response,0,sizeof(response));memcpy(response,request,8);
   length=24;response[1]=1;
   if(current && current==generation && media::valid()) execute(active);
   if(confirmedFailure || !media::valid()){response[1]=1;length=24;}
   phase.store(2);errno=saved;
 }
 void execute(uint32_t active){
   const unsigned op=request[1];
   char name[13]={};memcpy(name,request+8,12);
   if(op==0 || op==1){
     if(op==0){
       if(!closeDirectory() || !media::valid())return;
       errno=0;
       dir=opendir("/sdcard");
       if(!completed(dir!=nullptr,errno))return;
     }
     if(!dir)return;
     for(unsigned i=0;i<8;++i){
       if(!media::valid())return;
       errno=0;auto entry=readdir(dir);
       const int code=errno;
       const bool valid=completed(entry || code==0,code);
       if(!valid || !entry){
         if(closeDirectory() && valid)response[1]=2;
         return;
       }
       if(legal(entry->d_name,active)){
         memcpy(response+8,entry->d_name,12);response[1]=0;return;
       }
     }
     response[1]=3;return;
   }
   if(op!=2 || !legal(name,active))return;
   memcpy(response+8,request+8,16);
   char path[24];snprintf(path,sizeof path,"/sdcard/%s",name);
   const uint32_t off=rev1_get_u32(request+20);
   if(off>(1u<<30) || !media::valid())return;
   errno=0;
   FILE* fp=fopen(path,"rb");
   const bool opened=completed(fp!=nullptr,errno,true);
   if(!fp)return;
   if(opened && media::valid()){
     errno=0;
     const int rc=fseek(fp,off,SEEK_SET);
     if(completed(rc==0,errno) && media::valid()){
       errno=0;
       const size_t n=fread(response+24,1,232,fp);
       const int code=errno;
       if(completed(!ferror(fp),code)){length+=n;response[1]=n?0:2;}
     }
   }
   errno=0;
   const int rc=fclose(fp);
   if(!completed(rc==0,errno)){length=24;response[1]=1;}
 }
} exchangeFile;

bool writeSession(int& fd, uint32_t current, uint32_t family, uint64_t mountUs, uint32_t limit = recordsPerSegment) {
  // Coalesce queued records into at most eight aligned sectors. Keep the
  // single worker's transfer buffer off its 4 KiB stack.
  constexpr unsigned sectorRecords = 512 / sizeof(Record), maxSectors = 8;
  alignas(4) static Record batch[sectorRecords * maxSectors];
  unsigned count = 0;
  // Sync both header slots before admitting any records.
  unsigned untilBoundary = sectorRecords - headerSlots;
  unsigned target = untilBoundary;
  uint32_t lastWrite = millis(), lastSync = lastWrite, lastSpace = lastWrite;
  bool dirty = false;
  // A sector may end inside a multi-record event. Track the dequeue
  // boundary separately from the last successful write boundary.
  unsigned fragmentsLeft = 0;
  bool splitWrite = false;
  uint32_t remaining = limit - headerSlots;
  unsigned segment = 0;
  uint32_t chain = initialChainSeed(family, mountUs);
  auto flushBatch = [&]() {
    if (!count) return true;
    if (!writeAll(fd, batch, count * sizeof(Record))) {
      abandoned += count;  // Complete records in a partial write may still be readable.
      return false;
    }
    if (activeAttempt && !activeAttempt->data.load()) activeAttempt->data.store(bootStamp());
    if (!dataUs.load()) dataUs.store(bootStamp());
    awaitingSync += count;
    splitWrite = fragmentsLeft != 0;
    recordsWritten += count;
    advanced.store(millis());hasProgress.store(true);
    // Preserve the next sector end after any partial or multi-sector write.
    unsigned remainingInSector = (untilBoundary + sectorRecords - count % sectorRecords) % sectorRecords;
    untilBoundary = remainingInSector ? remainingInSector : sectorRecords;
    count = 0;
    lastWrite = millis();
    dirty = true;
    return true;
  };
  while (digitalRead(board::sdDetectN) == LOW && media::valid()) {
    exchangeFile.handle(current,family);
    if(confirmedFailure || !media::valid()){
      abandoned += count;
      errno=confirmedFailure?confirmedFailure:EIO;
      return false;
    }
    Pending sample;
    const bool got=xQueueReceive(queue, &sample, pdMS_TO_TICKS(20)) == pdTRUE;
    if(!media::valid()){
      abandoned += count + unsigned(got);
      return false;
    }
    if (got) {
      if (sample.session == current) {
        // CAN FD frames, calibration snapshots, oil calculations and
        // provisional GPS fixes reserve contiguous groups. Keep a group
        // together in one segment and one durable telemetry prefix.
        const auto type=sample.sample[1];
        const bool counted=type=='F' || type=='K';
        const bool triple=type=='J' || (type=='T' && sample.sample[2]=='2');
        const unsigned needed=triple ? 3u : counted ? 1u + sample.sample[27] : 1u;
        if (needed > remaining) {
          if (!flushBatch() || !nextSegment(fd, family, ++segment, mountUs, chain)) {
            ++abandoned;  // This dequeued sample has not entered a write batch.
            return false;
          }
          remaining = limit - headerSlots;
          untilBoundary = sectorRecords - headerSlots;
          lastSync = lastWrite = millis();
          dirty = false;
        }
        if (count == 0) {
          target = untilBoundary;
          if (untilBoundary == sectorRecords) {
            const unsigned queued = uxQueueMessagesWaiting(queue);
            const unsigned sectors = std::clamp((1u + queued) / sectorRecords, 1u, maxSectors);
            target = sectors * sectorRecords;
          }
        }
        if (!fragmentsLeft) fragmentsLeft=needed;
        --fragmentsLeft;
        --remaining;
        chain = sealChained(sample.sample, chain);
        batch[count++] = sample.sample;
      }
      else ++abandoned;
    }
    const uint32_t now = millis();
    if (count != 0 && (count == target || now - lastWrite >= 100)) {
      if (!flushBatch()) return false;
    }
    if (dirty && now - lastSync >= 1000 && (!splitWrite || !fragmentsLeft)) {
      // If a sector ended mid-event, drain at most six continuations
      // before committing. The final fragment can still be in RAM.
      // A failed tail write retires its batch in flushBatch. The prefix
      // stays in awaitingSync for loss accounting by the worker.
      if (splitWrite && !flushBatch()) return false;
      if (syncFile(fd) != 0 || !media::valid()) {
        abandoned += count;
        return false;
      }
      lastSync = now;
      dirty = false;
    }
    if (now - lastSpace >= 30000) {
      updateFreeSpace();  // Same worker owns SD and all filesystem calls.
      lastSpace = now;
    }
  }
  abandoned += count;
  return true;
}

// Qualify insertion on the storage worker. Removal during recording is still
// handled on the first observed open contact, before another batch is taken.
// Monotonic deadlines survive millis wrap and short RTOS sleeps. Two
// extra milliseconds cover a tick, two 10 us edges and 250 ppm drift.
int64_t deadline(unsigned ms) {return esp_timer_get_time()+1000LL*ms+2000;}
void waitThrough(int64_t until) {
  for (;;) {
    const auto left=until-esp_timer_get_time();
    if (left<=0) return;
    delay(unsigned((left+999)/1000));
  }
}
bool contactStaysClosed(unsigned durationMs) {
  const auto until=deadline(durationMs);
  for (;;) {
    // An observation before preemption cannot qualify a later deadline.
    const bool elapsed=esp_timer_get_time()>=until;
    if (!media::stable()) return false;
    if (elapsed) return true;
    delay(5);
  }
}

bool awaitSocket() {
#ifdef GR86_E9
  // Start the final dwell only after actually sampling high. A preempted
  // worker never credits time before the first observed release.
  constexpr unsigned finalMs=20;
  static_assert(media::readyMs>finalMs);
  if (!contactStaysClosed(media::readyMs-finalMs) || !media::isolationReleased()) return false;
  const auto until=deadline(finalMs);
  for (;;) {
    const bool elapsed=esp_timer_get_time()>=until;
    if (!media::isolationReleased()) return false;
    if (elapsed) return true;
    delay(5);
  }
#else
  return contactStaysClosed(media::readyMs);
#endif
}

// Only sustained physical absence can renew a retry entitlement. A short
// open, a PG edge or a changed qualification epoch still terminates the
// current transfer but is insufficient evidence of removal.
bool removalConfirmed() {
  if(digitalRead(board::sdDetectN)!=HIGH) return false;
#ifdef GR86_E9
  const auto epoch=media::contacts.load();
#endif
  const auto until=deadline(30);
  for(;;) {
    // Contact closure has no interrupt. Even if the worker was paused
    // after a HIGH sample, require another HIGH at or after the deadline.
    const auto now=esp_timer_get_time();
    if(digitalRead(board::sdDetectN)!=HIGH) return false;
#ifdef GR86_E9
    if(media::contacts.load()!=epoch) return false;
#endif
    if(now>=until) return true;
    waitThrough(std::min<int64_t>(until,now+5000));
  }
}

void worker(void*) {
  workerUs.store(bootStamp());
  uint32_t generation = 0;
  bool seatedRetryUsed = false;
  unsigned clockKHz = normalClockKHz;
  auto newInsertion=[&](){
    if(!removalConfirmed()) return false;
    clockKHz=normalClockKHz;
    seatedRetryUsed=false;
    recovering.store(false);
    return true;
  };
  // Keep the retry clock and its one-shot budget through PG chatter.
  // With no verified removal, an interrupted dwell starts again at the
  // same retry ceiling. Cancellation never shortens socket discharge.
  auto backoff=[&](unsigned ms) {
    const auto discharge=deadline(socketDischargeMs);
    const auto until=deadline(ms);
    clockKHz=recoveryClockKHz;
    for(;;) {
      if(newInsertion()){
        waitThrough(discharge);
        // Observe reinsertion promptly. The old 100 ms idle poll could
        // obscure whether a 500 ms backoff really ran to completion.
        while(digitalRead(board::sdDetectN)==HIGH) {
          cardState.store(REV1_SD_ABSENT);
          delay(5);
        }
        return false;
      }
      if(esp_timer_get_time()>=until) return true;
      delay(5);
    }
  };
#ifdef GR86_E9
  // One seated retry in total for current-limit or latch failures and
  // retryable media errors. A failed socket must never cycle indefinitely.
  auto socketFault=[&](){
    ++writeErrors;
    lastMediaError.store(EIO);
    cardState.store(REV1_SD_IO_ERROR);
    recovering.store(false);
    if (!seatedRetryUsed) {
      seatedRetryUsed=true;
      ++seatedRetries;
      recovering.store(true);
      backoff(mediaRetryBackoffMs);
    } else {
      do {
        while (digitalRead(board::sdDetectN)==LOW) delay(100);
      } while(!newInsertion());
      waitThrough(deadline(socketDischargeMs));
    }
  };
#endif
  // An MCU-only reset can leave the card charged. begin() has released the
  // bus and commanded the switch off. Keep other acquisition unblocked.
  waitThrough(deadline(socketDischargeMs));
  // 400 ms delayed enable + 107 ms ramp + 20 ms dwell in the test
  // envelope. Start the conservative 600 ms guard anew on each boot.
  waitThrough(deadline(450));
  for (;;) {
    if (digitalRead(board::sdDetectN) == HIGH) {
      if ((seatedRetryUsed || clockKHz==recoveryClockKHz) && !newInsertion()) continue;
      recovering.store(false);
      cardState.store(REV1_SD_ABSENT);
      delay(100);
      continue;
    }
    cardState.store(probing);
    media::startDwell();
    if(!media::stable()){
      delay(5);
      continue;
    }
    const auto index=attemptCount.fetch_add(1);
    activeAttempt=index<maxAttempts?&attempts[index]:nullptr;
    if (activeAttempt) activeAttempt->detect.store(bootStamp());
    if (!contactStaysClosed(30)) {
      ++interruptedInsertions;
      continue;
    }
#ifdef GR86_E9
    // Prove OFF before requesting power. No filesystem lease exists yet.
    if (!media::parkClock() || digitalRead(board::sdArmed)!=LOW || !media::stable()) {
      const bool interrupted=!media::stable();
      powerOff();
      stopIfHostUnsafe();
      if (interrupted) {
        ++interruptedInsertions;
      } else {
        // A failed low-level readback is a wiring or GPIO fault.
        // Do not energize a possibly shorted port or loop on it.
        cardState.store(REV1_SD_IO_ERROR);
        ++writeErrors;
        lastMediaError.store(EIO);
        do {
          while (digitalRead(board::sdDetectN) == LOW) delay(100);
        } while(!newInsertion());
      }
      waitThrough(deadline(socketDischargeMs));
      continue;
    }
#endif
#ifdef GR86_E9
    socketRequested=true;
#endif
    digitalWrite(board::sdEnable, HIGH);
    if (activeAttempt) activeAttempt->enable.store(bootStamp());
    if (!healthyUs.load()) {
      dataUs.store(0);cardUs.store(0);enableUs.store(bootStamp());
    }
    if (!awaitSocket() || !media::arm() || !media::valid()) {
      ++interruptedInsertions;
#ifdef GR86_E9
      const bool failedGate=media::sourceStable();
#endif
      powerOff();
      stopIfHostUnsafe();
#ifdef GR86_E9
      if (failedGate) {socketFault();continue;}
#endif
      if(clockKHz==recoveryClockKHz || seatedRetryUsed) backoff(socketDischargeMs);
      else waitThrough(deadline(socketDischargeMs));
      continue;
    }
    if (activeAttempt) activeAttempt->access.store(bootStamp());
    const bool pinsReady = media::valid();
    confirmedFailure=0;
    bool ok = false, failedWhileValid = false, retired = false;
    if (pinsReady) {
      lastMountClockKHz.store(clockKHz);
      if (clockKHz == recoveryClockKHz) {recovering.store(true);++slowerMountAttempts;}
      ok = media::mount(clockKHz);
      if (!ok && media::valid()) {
        ++mountFailures;
        if (clockKHz == normalClockKHz) {
          // Only retry initialization, before any file opens. A new insertion
          // gets the normal clock. Respect the entire discharge interval.
          powerOff();
          stopIfHostUnsafe();
          if(!backoff(socketDischargeMs)) ++interruptedInsertions;
          continue;
        }
        // Preserve a confirmed terminal fault through later GPIO changes.
        failedWhileValid=true;
      }
    }
    if (ok) {
      clockKHz = normalClockKHz;
      if (activeAttempt) activeAttempt->mounted.store(bootStamp());
      if (!healthyUs.load()) cardUs.store(bootStamp());
      updateFreeSpace();
    }
    errno = 0;
    uint32_t family = 0;
    int fd = ok ? createFile(family) : -1;
    int failure = fd < 0 ? errno : 0;
    if(ok && fd<0 && media::valid()) failedWhileValid=true;
    if (fd >= 0) {
      if (++generation == 0) ++generation;
      const uint64_t mountUs = esp_timer_get_time();
      familyStart=generation==1?1:2;
      ok = writeHeader(fd, mountUs, initialChainSeed(family, mountUs),family);
      if(!ok && media::valid()) failedWhileValid=true;
      if (ok && media::valid()) {
        hasProgress.store(false);hasSync.store(false);recovering.store(false);
        publishMark(generation,0);
        // Pair these stores with the slow path in admission(). Keep all
        // GPIO, driver and queue operations outside this short section.
#ifdef GR86_E9
        portENTER_CRITICAL(&markLock);
#endif
        session.store(generation);
        admissionStarted.store(true);
#ifdef GR86_E9
        portEXIT_CRITICAL(&markLock);
#endif
        cardState.store(REV1_SD_READY);
        ok = writeSession(fd, generation, family, mountUs);
        if (!ok) {
          failure = errno;
          if(media::valid()) failedWhileValid=true;
        }
        unconfirmed += awaitingSync;
        awaitingSync=0;
        cardState.store(probing);
        session.store(0);
        hasSync.store(false);hasProgress.store(false);
        freeKiB.store(UINT32_MAX);
        // Close only for resource reclamation after a loss. The host
        // transaction gate is still latched off, including implicit flushes.
        if(!media::valid())isolateSocket();
        exchangeFile.closeDirectory();
        exchangeFile.handle(0,0);  // Reject any pending request for this generation.
        retired=true;
      }
      if (!ok && !failure) failure = errno;
      if(!media::valid())isolateSocket();
      if (fd >= 0) {
        errno=0;
        if (close(fd) != 0) {
          const int saved=errno;
          ok=false;
          if (!failure) failure=saved;
          if (media::valid()) confirmFailure(saved);
        }
      }
    } else {
      ok = false;
    }
    const bool interrupted=!media::valid();
#ifdef GR86_E9
    const bool failedGate=interrupted && media::sourceStable() && !media::isolationReleased();
#endif
    powerOff();
    if (retired) {
      // session is already zero and the socket is off. A sender that has
      // not yet announced itself must recheck the generation, so it cannot
      // append behind this final drain, even on a terminal card fault.
      while (submitting.load()==generation) delay(1);
      Pending leftover;
      while (xQueueReceive(queue,&leftover,0)==pdTRUE) ++abandoned;
    }
    stopIfHostUnsafe();
    if (confirmedFailure) {
      ok=false;
      failure=confirmedFailure;
      failedWhileValid=true;
    }
    if(interrupted && !failedWhileValid){
      if(fd<0)++interruptedInsertions;
#ifdef GR86_E9
      if(failedGate) {socketFault();continue;}
#endif
      cardState.store(probing);
      recovering.store(true);
      hasSync.store(false);hasProgress.store(false);
      freeKiB.store(UINT32_MAX);
      if(clockKHz==recoveryClockKHz || seatedRetryUsed) backoff(socketDischargeMs);
      else waitThrough(deadline(socketDischargeMs));
      continue;
    }
    if (!ok) {
      cardState.store(failure == ENOSPC ? REV1_SD_FULL : REV1_SD_IO_ERROR);
      recovering.store(false);
      ++writeErrors;
      lastMediaError.store(failure);
      // A timeout or temporarily busy device may recover after power cycling.
      // Unclassified EIO can indicate damaged media. Leave it for inspection.
      if (!seatedRetryUsed && retryable(failure)) {
        // A contact glitch after a confirmed timeout must neither suppress
        // the one allowed retry nor replenish it. Only sustained removal
        // starts a new budget and restores the initial clock.
        if (newInsertion()) {
          waitThrough(deadline(socketDischargeMs));
          continue;
        }
        seatedRetryUsed = true;
        recovering.store(true);
        ++seatedRetries;
        backoff(mediaRetryBackoffMs);
        continue;
      }
      // A persistent full or failing card must not accumulate empty retries.
      do {
        while (digitalRead(board::sdDetectN) == LOW) delay(100);
      } while(!newInsertion());
    }
    waitThrough(deadline(socketDischargeMs));  // Allow the switched socket supply to discharge.
  }
}
}

void identify(uint64_t device,uint64_t boot,uint8_t reset){
  deviceId=device;bootToken=boot;resetCode=reset;
}
void isolateAtBoot() {
#ifdef GR86_E9
  gpio_set_level(gpio_num_t(board::sdEnable), LOW);
#endif
  pinMode(board::sdEnable, OUTPUT);
  isolateSocket();
}
void begin() {
  isolateAtBoot();
  pinMode(board::sdDetectN, INPUT_PULLUP);
  if(!media::install()){
    cardState.store(REV1_SD_IO_ERROR);++writeErrors;return;
  }
  externalQueueStorage = static_cast<uint8_t*>(
      heap_caps_malloc(largeDepth * sizeof(Pending), MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT));
  if (externalQueueStorage)
    queue = xQueueCreateStatic(largeDepth, sizeof(Pending), externalQueueStorage, &queueControl);
  if (!queue) {
    heap_caps_free(externalQueueStorage);
    externalQueueStorage = nullptr;
    queue = xQueueCreate(fallbackDepth, sizeof(Pending));
  }
  queueDepth = externalQueueStorage ? largeDepth : fallbackDepth;
  if (!queue || xTaskCreate(worker, "session-sd", 4096, nullptr, 1, nullptr) != pdPASS) {
    if (queue) vQueueDelete(queue);
    heap_caps_free(externalQueueStorage);
    externalQueueStorage = nullptr;
    queue = nullptr;
    queueDepth = 0;
    cardState.store(REV1_SD_IO_ERROR);
    ++writeErrors;
  }
}

namespace {
// The generation marker and the second session read are sequentially
// consistent with retirement. The losing side either counts its records
// here or leaves exactly the enqueued prefix for the worker to account.
bool enqueueGroup(Record* records, unsigned count, Admission ticket) {
  const uint32_t first = sequence;
  sequence += count;
  if (!ticket.id) {
    offline+=count;
    if (ticket.started) offlineAfterStart+=count;
    return false;
  }
  submitting.store(ticket.id);
  if (session.load()!=ticket.id) {
    abandoned+=count;
    submitting.store(0);
    return false;
  }
  unsigned sent=0;
  if (count==1 || uxQueueSpacesAvailable(queue)>=count) {
    for (;sent<count;++sent) {
      rev1_put_u32(records[sent].data()+4,first+sent);
      Pending pending{records[sent],ticket.id};
      if (xQueueSend(queue,&pending,0)!=pdTRUE) break;
    }
  }
  overflow+=count-sent;
  submitting.store(0);
  return sent==count;
}
}

void capture(Record sample) {
  enqueueGroup(&sample,1,admission());
}

uint32_t captureFix(Record (&group)[3]) {
  const auto ticket=admission();
  return enqueueGroup(group,3,ticket)?ticket.id:0;
}

void captureDisposition(Record decision, uint32_t mount) {
  if (!mount) return;
  auto ticket=admission();
  if (ticket.id!=mount) ticket.id=0;
  enqueueGroup(&decision,1,ticket);
}

void captureCan2Group(Record* records, unsigned count) {
  if (count && count<=7) enqueueGroup(records,count,admission());
}

void captureCan1Diagnostics(uint64_t observedUs, uint64_t missed, uint64_t overrun,
                            uint64_t restartDiscarded, uint32_t statusReadFailures) {
  // Only the acquisition owner calls this. Describe nonzero boot counters on
  // each new mount, then emit changes at the sketch's diagnostic cadence.
  static uint32_t reportedMount = 0;
  static std::array<uint64_t, 4> reported{};
  const auto ticket=admission();
  const uint32_t current=ticket.id;
  if (!current) return;
  if (current != reportedMount) {
    reported.fill(0);
    reportedMount = current;
  }
  const std::array<uint64_t, 4> totals{missed, overrun, restartDiscarded, statusReadFailures};
  for (size_t lane = 0; lane < totals.size(); ++lane) {
    if (totals[lane] == reported[lane]) continue;
    Record row = event('Y', static_cast<uint8_t>(lane), observedUs);
    rev1_put_u64(row.data() + 16, totals[lane]);
    if (enqueueGroup(&row, 1, ticket)) reported[lane] = totals[lane];
  }
}

void captureOil(Record sample, const oil::Calibration& calibration, uint32_t revision, const OilInputs* inputs, float alpha) {
  static uint32_t describedMount = 0, describedRevision = 0;
  const auto ticket=admission();
  const uint32_t current=ticket.id;
  if (current && (current != describedMount || revision != describedRevision)) {
    auto info = calibrationRecords(calibration, rev1_get_u64(sample.data() + 8));
    if (enqueueGroup(info.data(), info.size(), ticket)) {
      describedMount = current;
      describedRevision = revision;
    }
  }
  // A nearly full queue may still accommodate the pressure reading. Its CRC
  // identifies the calibration, and the next reading retries a missing snapshot.
  if (inputs && inputs->calculated && inputs->revision==revision) {
    Record group[3];inputs->describe(group,alpha);group[2]=sample;
    enqueueGroup(group,3,ticket);
  } else enqueueGroup(&sample, 1, ticket);
}

uint64_t capture(const twai_message_t& can) {
  if (can.data_length_code > 8) return 0;
  Frame frame{};
  frame.receivedUs = static_cast<uint64_t>(esp_timer_get_time());
  frame.identifier = can.identifier;
  frame.extended = can.extd;
  frame.remote = can.rtr;
  frame.dlc = can.data_length_code;
  if (!frame.remote) memcpy(frame.data, can.data, frame.dlc);
  capture(canRecord(frame));
  return frame.receivedUs;
}

bool requestFile(const uint8_t* req, size_t length) {
 auto& f=exchangeFile;
 const auto id=activeSession();
 if(length!=24 || req[0]!=1 || req[1]>2 || f.phase.load()!=0 || !id)return false;
 f.generation=id;memcpy(f.request,req,24);f.phase.store(1);return true;
}
size_t collectFile(uint8_t* out) {
 auto& f=exchangeFile;
 if(f.phase.load()!=2)return 0;
 size_t n=f.length;memcpy(out,f.response,n);
 if(activeSession()!=f.generation){out[1]=1;n=24;}
 f.phase.store(0);return n;
}

void storageStatus(uint8_t (&out)[32],uint32_t resets) {
 const auto sd=cardState.load();const uint32_t now=millis();
 const bool lost=sd==REV1_SD_READY && session.load() && !activeSession();
 const uint32_t syncAge=hasSync.load()?now-synced.load():UINT32_MAX;
 const uint32_t progress=hasProgress.load()?now-advanced.load():UINT32_MAX;
 const auto available=sd==REV1_SD_READY?freeKiB.load():UINT32_MAX;
 out[0]=1;
 out[1]=(lost || recovering.load())?3:sd==probing?1:sd==REV1_SD_ABSENT?5:
   sd==REV1_SD_FULL?6:sd==REV1_SD_IO_ERROR?7:sd!=REV1_SD_READY?0:
   !hasSync.load() && !hasProgress.load()?1:
   syncAge<=2500 && progress<=1200 && available!=UINT32_MAX && now-checkedSpace.load()<65000?2:4;
 out[2]=sd;out[3]=uint8_t(lastMediaError.load());
 const uint32_t losses=offlineAfterStart+overflow+abandoned.load()+unconfirmed.load();
 uint32_t values[]={syncAge,losses,seatedRetries.load()+slowerMountAttempts.load(),
   available,available==UINT32_MAX?UINT32_MAX:now-checkedSpace.load(),resets,progress};
 for(unsigned i=0;i<7;++i)rev1_put_u32(out+4+4*i,values[i]);
}

bool wireStatus(uint8_t& logging, uint8_t& sd, uint32_t& dropped, uint32_t& free) {
  sd = cardState.load();
  if (sd == probing) return false;
  uint8_t snapshot[32];storageStatus(snapshot,0);
  logging = snapshot[1]==2 ? REV1_LOG_RECORDING :
            sd == REV1_SD_ABSENT ? REV1_LOG_STOPPED : REV1_LOG_ERROR;
  dropped = rev1_get_u32(snapshot+8);
  free = sd == REV1_SD_READY ? freeKiB.load() : 0;
  return sd != REV1_SD_READY || free != UINT32_MAX;
}

void printStatus(Print& output) {
#ifdef GR86_E9
  output.printf("SD invalidations pg=%u contact=%u\n",unsigned(media::trips.load()),unsigned(media::contacts.load()));
#endif
  const auto healthy=healthyUs.load();
  output.printf("SD start us worker=%lu enable=%lu card=%lu data=%lu synced_data=%lu\n",
                (unsigned long)workerUs.load(), (unsigned long)enableUs.load(),
                (unsigned long)cardUs.load(), (unsigned long)dataUs.load(), (unsigned long)healthy);
  const auto total=attemptCount.load();
  output.printf("SD attempts=%u lost=%u\n",total,total>maxAttempts?total-maxAttempts:0);
  for (unsigned i=0;i<total && i<maxAttempts;++i) {
    const auto& a=attempts[i];
    output.printf("SD attempt %u us detect=%u enable=%u access=%u mount=%u data=%u sync=%u\n",
        i+1,unsigned(a.detect.load()),unsigned(a.enable.load()),unsigned(a.access.load()),
        unsigned(a.mounted.load()),unsigned(a.data.load()),unsigned(a.sync.load()));
  }
  output.printf("SD I/O: max_write_us=%lu max_sync_us=%lu\n",
                (unsigned long)maxWriteUs.load(), (unsigned long)maxSyncUs.load());
  output.printf("SD queue: depth=%u pending=%u memory=%s\n", queueDepth,
                queue ? unsigned(uxQueueMessagesWaiting(queue)) : 0,
                externalQueueStorage ? "PSRAM" : queue ? "internal" : "unavailable");
  output.printf("SD recovery: seated_retries=%lu last_errno=%d backoff_ms=%lu\n",
                (unsigned long)seatedRetries.load(), lastMediaError.load(), (unsigned long)mediaRetryBackoffMs);
  output.printf("SD mount: last_ceiling_kHz=%u mount_failures=%lu slower_attempts=%lu\n",
                lastMountClockKHz.load(), (unsigned long)mountFailures.load(),
                (unsigned long)slowerMountAttempts.load());
  output.printf("Session SD: active=%u events=%lu offline=%lu queue_full=%lu written=%lu abandoned=%lu errors=%lu interrupted_insertions=%lu\n",
                activeSession() != 0, (unsigned long)sequence, (unsigned long)offline,
                (unsigned long)overflow, (unsigned long)recordsWritten.load(),
                (unsigned long)abandoned.load(), (unsigned long)writeErrors.load(),
                (unsigned long)interruptedInsertions.load());
  const auto mark=activeMark();
  output.printf("SD session generation=%lu first_data_sync_us=%llu\n",
                (unsigned long)mark.generation,(unsigned long long)mark.first);
}
}
