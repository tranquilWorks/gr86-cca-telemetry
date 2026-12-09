"""Minimal shared native declarations for the production Arduino I2C drivers."""
ARDUINO = """
#pragma once
#include <cstdint>
#include <cstdio>
#define INPUT 1
uint32_t micros();
void pinMode(int,int);
int digitalRead(int);
struct Print { template<class... T> void printf(const char*, T...) {} };
"""
WIRE = """
#pragma once
#include <cstdint>
#include <cstddef>
struct TwoWire {
  void beginTransmission(uint8_t);
  void write(uint8_t);
  int endTransmission(bool stop=true);
  size_t requestFrom(uint8_t,size_t);
  int read();
};
extern TwoWire Wire;
"""
