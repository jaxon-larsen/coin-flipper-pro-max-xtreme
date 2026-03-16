//
// Created by aidan on 3/12/2026.
//

#if defined(_WIN32)
    #include <windows.h>
    #include <wincrypt.h>
#elif defined(__linux__)
    #include <sys/random.h>
#include <pthread.h>
#elif defined(__APPLE__)
    #include <Security/SecRandom.h>
#include <pthread.h>
#endif

#include <stdlib.h>
#include <string.h>
#include "libargon.h"
#include "hash.h"



void hash(const unsigned char *vals, const int valsize, unsigned char *block, const int blocksize) {
    size_t *new_vals = malloc((valsize + 1)*sizeof(size_t));
    new_vals[0] = blocksize;
    memcpy(new_vals + 1, vals, valsize*sizeof(size_t));
    if (blocksize<=64) {
        unsigned char *tmp = BLAKEhash((unsigned char*)new_vals, (valsize+1), 64);
        memcpy(block, tmp, blocksize);
        free(tmp);
        free(new_vals);
        return;
    }
    const int r = (blocksize + 31)/32 - 2;
    const int partial_bytes = blocksize%32;
    const int last_block_size = (partial_bytes == 0) ? 32 : partial_bytes;
    unsigned char **Avals = malloc(sizeof(unsigned char*)*(r+2));
    Avals[0] = BLAKEhash((unsigned char*)new_vals, (valsize+1), 64);
    for (int i = 1; i <= r; i++) {
        Avals[i] = BLAKEhash(Avals[i-1], 64, 64);
    }
    Avals[r+1] = BLAKEhash(Avals[r], 64, last_block_size);
    memcpy(block + (r+1)*32, Avals[r+1], last_block_size);
    for (int i = 0; i < r+1; i++) {
        memcpy(block + i*32, Avals[i], 32);
        free(Avals[i]);
    }

    free(Avals[r+1]);
    free(new_vals);
    free(Avals);
}
void generate_salt(unsigned char *buff) {
#ifdef _WIN32
    BCryptGenRandom(NULL, buff, 16, BCRYPT_USE_SYSTEM_PREFERRED_RNG);
#elif defined(__linux__)
    getrandom(buff, 16, 0);
#elif defined(__APPLE__)
    SecRandomCopyBytes(kSecRandomDefault, 16, buff);
#endif

}
#ifdef _WIN32
DWORD WINAPI threader(void *arg) {
    hashvals *a = arg;
    hash(a->vals, a->valsize, a->block, a->blocksize);
    free(a);
    return 0;
}
#else
void *threader(void *arg) {
    hashvals *a = arg;
    hash(a->vals, a->valsize, a->block, a->blocksize);
    free(a);
    return NULL;
}
#endif

size_t *Argon2(const unsigned char *password, const int passwordlen, unsigned char *salt, const int generate_hash) {
    constexpr int num_threads = 4;
    constexpr int taglen = 64;
    constexpr int memsize = 256;
    if (generate_hash == 1) {
        generate_salt(salt);
    }
    unsigned char *buff = malloc(sizeof(char)*(20+passwordlen));
    int curr_size = 4;
    buff[0] =  (unsigned char)num_threads;
    buff[1] = (unsigned char)taglen;
    buff[2] = (unsigned char)memsize;
    buff[3] = (unsigned char)passwordlen;
    memcpy(buff + curr_size, salt, 16);
    curr_size = curr_size + 16;
    memcpy(buff + curr_size, password, passwordlen);
    curr_size = curr_size + passwordlen;
    unsigned char *H = BLAKEhash(buff, curr_size, 64);
    constexpr int numblocks = memsize/4*num_threads;
    unsigned char ***newhash = malloc(numblocks * sizeof(unsigned char**));
    for (int i = 0; i < numblocks; i++) {
        newhash[i] = malloc(num_threads * sizeof(size_t*));
        for (int j = 0; j < num_threads; j++) {
            newhash[i][j] = malloc(1024);
        }
    }
    #ifdef _WIN32
    HANDLE threadid[4];
    #else
    pthread_t threadid[4];
    #endif

    for (int i =0; i<numblocks; i++) {
        for (int j = 0; j <num_threads; j++) {
            hashvals *args = malloc(sizeof(hashvals));
            args->vals = H;
            args->valsize = 64;
            args ->block = newhash[i][j];
            args ->blocksize = 1024;
#ifdef _WIN32
            threadid[j] = CreateThread(NULL, 0, threader, args, 0, NULL);
#else
            pthread_create(&threadid[j], NULL, threader, args);
#endif
        }
        #ifdef _WIN32
        WaitForMultipleObjects(4, threadid, true, INFINITE);
        for (int k = 0; k < 4; k++) {
            CloseHandle(threadid[k]);
        }
        #else
        for (int k = 0; k < num_threads; k++) {
            pthread_join(threadid[k], NULL);
        }
        #endif

    }
    size_t *blockC = malloc(1024);
    memcpy(blockC, newhash[numblocks-1][0], 1024);
    for (int i = 1; i < num_threads; i++) {
        for (int j = 0; j < 1024/sizeof(size_t); j++) {
            blockC[j] ^= newhash[numblocks-1][i][j];


        }
    }
    size_t *final_hash = malloc(64);
    hash((unsigned char*)blockC, 1024/sizeof(size_t), (unsigned char*)final_hash, 64);
    free(blockC);
    for (int i = 0; i < numblocks; i++) {
        for (int j = 0; j < num_threads; j++) {
            free(newhash[i][j]);
        }
        free(newhash[i]);
    }
    free(newhash);
    free(buff);
    free(H);
    return final_hash;
}