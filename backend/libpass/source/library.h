#ifndef COINFLIPPING_LIBRARY_H
#define COINFLIPPING_LIBRARY_H
#include <stdbool.h>
typedef enum {
    CAPITALILLETTER,
    NUMBER,
    SPECIALCHARACTER,
    MININPUTLENGTH,
    NOERROR,
    NUMERRORS
} passerrors;

typedef struct {bool valid; bool errors[NUMERRORS]; passerrors numerrors;} validate;

static bool contains_valid_special_char(const char input) {
    if (
    input == '!'
            || input == '@'
            || input == '#'
            || input == '$'
            || input == '+'
            || input == '='
            || input == '_'
            || input == '.'
            || input == ','
            || input == '`'
            || input == '~'
            || input == '*'
            || input == '?') {
        return true;
            }
    return false;
}
#endif // COINFLIPPING_LIBRARY_H