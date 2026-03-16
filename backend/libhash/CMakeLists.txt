cmake_minimum_required(VERSION 3.10)
project(hashing C)

set(CMAKE_C_STANDARD 23)

add_library(hashing SHARED libargon.c hash.c)

if(WIN32)
    target_link_libraries(hashing bcrypt)
else()
    target_link_libraries(hashing pthread)
endif()
if(APPLE)
    target_link_libraries(hashing "-framework Security")
endif()

