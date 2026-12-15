#pragma once
#include <cstring>
#include <vector>
struct Preferences {
  static inline std::vector<unsigned char> bytes;
  bool begin(const char* ns,bool){return !strcmp(ns,"cca_rev1");}
  void end(){}
  size_t putBytes(const char* key,const void* src,size_t n){
    if(strcmp(key,"oil_model"))return 0;
    bytes.resize(n);memcpy(bytes.data(),src,n);return n;
  }
  size_t getBytes(const char* key,void* dst,size_t n){
    if(strcmp(key,"oil_model") || n!=bytes.size())return 0;
    memcpy(dst,bytes.data(),n);return n;
  }
};
