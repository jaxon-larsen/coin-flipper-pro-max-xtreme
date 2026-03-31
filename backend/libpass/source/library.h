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

void cleaninput(const char *input, const int length, char **result);
bool validate_password(const char *password, const int passlen);
int get_password_error_mask(void);
const char *get_password_error_message(const int error_code);
int get_password_min_length(void);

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