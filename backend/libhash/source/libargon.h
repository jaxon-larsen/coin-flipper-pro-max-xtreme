//
// Created by aidan on 3/12/2026.
//

#ifndef TEST_C_ARGON2_H
#define TEST_C_ARGON2_H
typedef struct {unsigned char *vals; int valsize; unsigned char *block; int blocksize;} hashvals;
size_t *Argon2(const unsigned char *password, int passwordlen, unsigned char *salt, int generate_hash);
#endif //TEST_C_ARGON2_H