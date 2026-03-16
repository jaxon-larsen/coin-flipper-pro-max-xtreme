//
// Created by aidan on 3/10/2026.
//

#ifndef TEST_C_HASH_H
#define TEST_C_HASH_H
#include <stddef.h>
size_t rotateright( size_t v,  int theta);
void mix( size_t va,  size_t vb,  size_t vc,  size_t vd, size_t *v,  size_t x,  size_t y);
void compress(size_t hash[8], const unsigned int passchunk[128], __uint128_t t, bool islast);
unsigned char *BLAKEhash(const unsigned char *message,  int passbytelen,  int hashlen);

#endif //TEST_C_HASH_H