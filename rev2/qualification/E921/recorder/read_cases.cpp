// Link wrappers affect only this process, whose working directory is a fresh fixture.
// Keep real libc file contents, directory cursor, close/reopen and worker teardown.
static std::string operation, mode;
static bool injectedRead=false;
static unsigned calls=0;
bool attempt(const char* name){
 if(operation!=name || calls)return false;
 ++calls;
 assert(activeSession()==1 && media::valid());
 if(mode=="cut"){pgLoss(nullptr);errno=EIO;return true;}
 if(mode=="eio" || mode=="reseat"){errno=EIO;return true;}
 if(mode=="timeout" || mode=="upgrade"){errno=ETIMEDOUT;return true;}
 if(mode=="again"){errno=EAGAIN;return true;}
 return false;
}
extern "C" DIR* __real_opendir(const char*);
extern "C" dirent* __real_readdir(DIR*);
extern "C" int __real_closedir(DIR*);
extern "C" int __real_fseek(FILE*,long,int);
extern "C" int __real_fclose(FILE*);
extern "C" size_t __real_fread(void*,size_t,size_t,FILE*);
extern "C" int __real_ferror(FILE*);
extern "C" DIR* __wrap_opendir(const char* path){
 assert(!strcmp(path,"/sdcard"));
 return attempt("opendir")?nullptr:__real_opendir(".");
}
extern "C" dirent* __wrap_readdir(DIR* dir){
 if(attempt("readdir"))return nullptr;
 for(;;){
   auto e=__real_readdir(dir);
   if(!e || (operation!="closedir" && mode!="empty"))return e;
 }
}
extern "C" int __wrap_closedir(DIR* dir){
 int rc=__real_closedir(dir);
 if(mode=="upgrade" && calls){errno=EIO;return -1;}
 return attempt("closedir")?-1:rc;
}
extern "C" int __wrap_fseek(FILE* f,long n,int whence){
 return attempt("fseek")?-1:__real_fseek(f,n,whence);
}
extern "C" size_t __wrap_fread(void* data,size_t size,size_t n,FILE* f){
 if(attempt("fread")){
   injectedRead=true;
   // A short prefix with ferror set is never a successful USB payload.
   const int saved=errno;
   auto done=__real_fread(data,size,2,f);
   errno=saved;
   return done;
 }
 return __real_fread(data,size,n,f);
}
extern "C" int __wrap_ferror(FILE* f){
 return injectedRead?1:__real_ferror(f);
}
extern "C" int __wrap_fclose(FILE* f){
 int rc=__real_fclose(f);
 if(mode=="upgrade" && calls){errno=EIO;return EOF;}
 return attempt("fclose")?EOF:rc;
}
void observe(){
 if(now()>2300 && now()%125==0 && activeSession())single();
 if(now()==1800){
   assert(activeSession()==1 && activeMark().first);
   uint8_t req[24]={1,2};
   memcpy(req+8,mode=="missing"?"BBBBCCCC.GR1":"AABBCCDD.GR1",12);
   if(mode=="refuse")req[8]='/';
   if(mode=="eof")req[20]=30;
   if(operation.find("dir")!=std::string::npos)req[1]=0;
   assert(requestFile(req,sizeof(req)));
 }
 if(now()==1860){
   uint8_t reply[256]{};
   auto n=collectFile(reply);
   assert(n>=24);
   if(n>24)assert(n==40 && !memcmp(reply+24,"previous session",16));
   printf("USB,%u,%zu,%u\n",reply[1],n,calls);
 }
 if(now()==1880 || now()==2550 || now()==4650){
   uint8_t h[32]{};
   storageStatus(h,42);
   printf("STATUS,%u,%u,%u,%u,%d,%u,%u,%u\n",now(),h[1],h[2],writeErrors.load(),
          lastMediaError.load(),activeSession(),unsigned(socketPower),seatedRetries.load());
   if(now()==4650)throw Finished{};
 }
}
int main(int argc,char** argv){
 assert(argc==3);
 operation=argv[1];mode=argv[2];scenario="transfer";
 drop=2000;rise=2020;
 recording::identify(0x123456,0xabcdef,5);
 recording::begin();
 try{callback(nullptr);return 2;}catch(const Finished&){}
}
