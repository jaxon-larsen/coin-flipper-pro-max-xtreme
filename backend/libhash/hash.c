//
// Created by aidan on 3/10/2026.
//

#include "hash.h"

#include <stdlib.h>

constexpr size_t IV[8] = {
    0x6a09e667f3bcc908, 0xbb67ae8584caa73b,
    0x3c6ef372fe94f82b, 0xa54ff53a5f1d36f1,
    0x510e527fade682d1, 0x9b05688c2b3e6c1f,
    0x1f83d9abfb41bd6b, 0x5be0cd19137e2179
};
const int SIGMA[10][16] = {
    {0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15},
    {14, 10, 4, 8, 9, 15, 13, 6, 1, 12, 0, 2, 11, 7, 5, 3},
    {11, 8, 12, 0, 5, 2, 15, 13, 10, 14, 3, 6, 7, 1, 9, 4},
    {7, 9, 3, 1, 13, 12, 11, 14, 2, 6, 5, 10, 4, 0, 15, 8},
    {9, 0, 5, 7, 2, 4, 10, 15, 14, 1, 11, 12, 6, 8, 3, 13},
    {2, 12, 6, 10, 0, 11, 8, 3, 4, 13, 7, 5, 15, 14, 1,  9},
    {12, 5, 1, 15, 14, 13, 4, 10, 0, 7, 6, 3, 9, 2, 8, 11},
    {13, 11, 7, 14, 12, 1, 3, 9, 5, 0, 15, 4, 8, 6, 2, 10},
    {6, 15, 14, 9, 11, 3, 0, 8, 12, 2, 13, 7, 1, 4, 10, 5},
    {10, 2, 8, 4, 7, 6, 1, 5, 15, 11, 9, 14, 3, 12, 13, 0}
};

size_t rotateright(const size_t v, const int theta) {
    const size_t shifted = v>>theta;
    const __uint128_t rotated = v<<(64-theta);
    const size_t combined = shifted|rotated;
    return combined;
}
void mix(const size_t va, const size_t vb, const size_t vc, const size_t vd,size_t *v, const size_t x, const size_t y) {
    v[va] = v[va] + v[vb] + x;
    v[vd] = rotateright(v[vd]^v[va], 32);
    v[vc] = v[vc] + v[vd];
    v[vb] = rotateright(v[vb]^v[vc], 24);
    v[va] = v[va] + v[vb] + y;
    v[vd] = rotateright(v[vd]^v[va], 16);
    v[vc] = v[vc] + v[vd];
    v[vb] = rotateright(v[vb]^v[vc], 63);
}

void compress(size_t hash[8], const unsigned int passchunk[128], const __uint128_t t, const bool islast) {
    size_t vector[16];
    for (int i = 0; i<16; i++) {
        if (i<8) {
            vector[i] = hash[i];
        }
        else {
            vector[i] = IV[i-8];
        }
    }
    vector[12] = vector[12]^t&0xFFFFFFFFFFFFFFFF;
    vector[13] = vector[13]^((t>>64)&0xFFFFFFFFFFFFFFFF);
    if (islast) {
        vector[14] = vector[14]^0xFFFFFFFFFFFFFFFF;
    }
    size_t m[16] = {0};
    for (int i = 0; i<16; i++) {
        for (int j = 0; j<8; j++) {
            m[i] = m[i] | ((size_t)passchunk[i*8 + j] << (j*8));
        }
    }
    for (int i = 0; i<12; i++) {
        const int num = i%10;
        int j = 0;
        mix(0, 4, 8, 12, vector, m[SIGMA[num][j]],m[SIGMA[num][j+1]]);
        j = j + 2;
        mix(1, 5, 9, 13, vector, m[SIGMA[num][j]],m[SIGMA[num][j+1]]);
        j = j + 2;
        mix(2, 6, 10, 14, vector, m[SIGMA[num][j]],m[SIGMA[num][j+1]]);
        j = j + 2;
        mix(3, 7, 11, 15, vector, m[SIGMA[num][j]],m[SIGMA[num][j+1]]);
        j = j + 2;
        mix(0, 5, 10, 15, vector, m[SIGMA[num][j]],m[SIGMA[num][j+1]]);
        j = j + 2;
        mix(1, 6, 11, 12, vector, m[SIGMA[num][j]],m[SIGMA[num][j+1]]);
        j = j + 2;
        mix(2, 7, 8, 13, vector, m[SIGMA[num][j]],m[SIGMA[num][j+1]]);
        j = j + 2;
        mix(3, 4, 9, 14, vector, m[SIGMA[num][j]],m[SIGMA[num][j+1]]);
    }
    for (int i = 0; i<8; i++) {
        hash[i] = hash[i]^vector[i];
        hash[i] = hash[i]^vector[8+i];
    }
}
 unsigned char *BLAKEhash(const unsigned char *message, const int passbytelen, const int hashlen) {
    unsigned char *final_hash = {nullptr};
    if (hashlen<=64) {
        size_t hash[8];
        for (int i = 0; i <8; i++) {
            hash[i] = IV[i];
        }
        hash[0] = hash[0]^(0x01010000 + hashlen);
        int bytescompressed = 0;
        int bytesleft = passbytelen;
        unsigned int chunk[128];
        while (bytesleft>128) {
            for (int i = 0; i<128; i++) {
                chunk[i] = (unsigned int)message[bytescompressed + i];
            }
            bytescompressed = bytescompressed + 128;
            bytesleft = bytesleft - 128;
            compress(hash, chunk,(__uint128_t)bytescompressed, false);
        }

        for (int i = 0; i<128; i++) {
            if (i < bytesleft) {
                chunk[i] = (unsigned int)message[bytescompressed + i];
            }
            else {
                chunk[i] = 0;
            }
        }
        compress(hash, chunk, (__uint128_t)bytescompressed, true);
        final_hash = malloc(hashlen);
        const int num8bytes = hashlen/8;
        const int numibytes = hashlen%8;
        for (int i = 0; i<num8bytes*8 + numibytes; i++) {
            final_hash[i] = (unsigned char)((hash[i/8] >> (i%8*8)) & 0xFF);
        }
    }
    return final_hash;
 }