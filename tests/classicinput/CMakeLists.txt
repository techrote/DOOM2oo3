cmake_minimum_required(VERSION 3.24)
project(classicinput_parser_tests LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

add_executable(classicinput_parser_tests parser_tests.cpp)
target_include_directories(classicinput_parser_tests PRIVATE "${CMAKE_CURRENT_LIST_DIR}/../../src")

enable_testing()
add_test(NAME classicinput_parser COMMAND classicinput_parser_tests)
