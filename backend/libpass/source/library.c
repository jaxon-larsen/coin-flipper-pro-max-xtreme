#include "library.h"
#include "ctype.h"
#include <stdlib.h>
#include <string.h>
#include <stdbool.h>
#define MININPUTLEN 14
#define STR(x) #x
#define XSTR(x) STR(x)
static int mininputlength = MININPUTLEN;
static int maxinputlength = 1024;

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

validate validate_password(const char *password, const int passlen) {
    validate new_valid = {};
    new_valid.valid = false;
    new_valid.errors[CAPITALILLETTER] = false;
    new_valid.errors[NUMBER] = false;
    new_valid.errors[SPECIALCHARACTER] = false;
    new_valid.errors[MININPUTLENGTH] = false;
    new_valid.numerrors = 0;
    bool capital = false;
    bool number = false;
    bool specchar = false;
    if (passlen < mininputlength) {
        new_valid.errors[MININPUTLENGTH] = true;
        new_valid.valid = false;
        new_valid.numerrors++;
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
        new_valid.valid = false;
        new_valid.errors[CAPITALILLETTER] = true;
        new_valid.numerrors++;

    }
    if (number == false) {
        new_valid.valid = false;
        new_valid.errors[NUMBER] = true;
        new_valid.numerrors++;

    }
    if (specchar == false) {
        new_valid.valid = false;
        new_valid.errors[SPECIALCHARACTER] = true;
        new_valid.numerrors++;
    }
    return new_valid;
}

char **get_messages(void) {
    return errormessages;
}

int min_input_len(void) {
    return mininputlength;
}

int numerrors(void) {
    return NUMERRORS;
}