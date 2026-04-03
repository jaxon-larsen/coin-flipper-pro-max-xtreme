#include "library.h"
#include "ctype.h"
#include <stdlib.h>
#include <string.h>
#include <stdbool.h>
#define MININPUTLEN 14
#define STR(x) #x
#define XSTR(x) STR(x)
int mininputlength = MININPUTLEN;
int maxinputlength = 1024;
static bool founderrors[NUMERRORS] = {false};
static char *errormessages[NUMERRORS] = {
    [CAPITALILLETTER] = "Password requires a capital letter.",
    [NUMBER] = "Password requires a number.",
    [SPECIALCHARACTER] = "Password requires a special character.",
    [MININPUTLENGTH] = "Password must be at least "XSTR(MININPUTLEN)" characters long."
};

void cleaninput(const char *input, const int length, char *result) {
    if (length<maxinputlength) {
        int k = 0;
        for (int i = 0; i<length; i++) {
            if (isalnum(input[i])!=0|| contains_valid_special_char(input[i])!=0) {
                result[k] = input[i];
                k++;
            }
        }
        result[k] = 0;
    }
}

bool validate_password(const char *password, const int passlen) {
    memset(founderrors, false, NUMERRORS*sizeof(bool));
    bool capital = false;
    bool number = false;
    bool specchar = false;
    bool valid = true;

    if (passlen < mininputlength) {
        founderrors[MININPUTLENGTH] = true;
        valid = false;
    }
    for (int i = 0; i<passlen; i++) {
        if (isupper(password[i])) {
            capital = true;
        }
        if (isdigit(password[i])) {
            number = true;
        }
        if (contains_valid_special_char(password[i])) {
            specchar = true;
        }
    }
    if (capital == false) {
        valid = false;
        founderrors[CAPITALILLETTER] = true;
    }
    if (number == false) {
        valid = false;
        founderrors[NUMBER] = true;
    }
    if (specchar == false) {
        valid = false;
        founderrors[SPECIALCHARACTER] = true;
    }
    return valid;
}

bool *get_errors(void) {
    return founderrors;
}

char **get_messages(void) {
    return errormessages;
}