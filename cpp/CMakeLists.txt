cmake_minimum_required(VERSION 3.10)
project(member3 VERSION 2.0.0 LANGUAGES C CXX)

set(CMAKE_C_STANDARD 99)
set(CMAKE_C_STANDARD_REQUIRED ON)
set(CMAKE_C_EXTENSIONS OFF)
set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

# Embedded automotive build settings
if(CMAKE_BUILD_TYPE STREQUAL "")
    set(CMAKE_BUILD_TYPE Release)
endif()

# Base compile options common to all
add_compile_options(-Wall -Wextra -Wpedantic)

# C-specific options
if(CMAKE_C_COMPILER_ID MATCHES "GNU|Clang")
    add_compile_options(-Werror)
    add_compile_options(-ffunction-sections -fdata-sections)
    if(NOT CMAKE_BUILD_TYPE STREQUAL "Debug")
        add_link_options(-Wl,--gc-sections)
    endif()
endif()

# C++-specific options
if(CMAKE_CXX_COMPILER_ID MATCHES "GNU|Clang")
    add_compile_options(-Werror)
    add_compile_options(-fno-exceptions -fno-rtti)
    add_compile_options(-ffunction-sections -fdata-sections)
    if(NOT CMAKE_BUILD_TYPE STREQUAL "Debug")
        add_link_options(-Wl,--gc-sections)
    endif()
endif()

# Build the member3 static library (C + C++ sources)
add_library(member3 STATIC
    member3_stub.cpp
    src/safety_gate.c
)
target_include_directories(member3 PUBLIC ${CMAKE_SOURCE_DIR}/include)

# Target-specific compile options override per language
target_compile_options(member3 PUBLIC
    $<$<LANG:C>:-Werror>
    $<$<LANG:CXX>:-fno-exceptions -fno-rtti>
)

# Optional example executable (only when explicitly requested)
option(BUILD_EXAMPLE "Build embedded example" OFF)
if(BUILD_EXAMPLE)
    add_executable(member3_embedded_example
        ${CMAKE_SOURCE_DIR}/examples/embedded_example.cpp
    )
    target_link_libraries(member3_embedded_example PRIVATE member3)
    target_compile_features(member3_embedded_example PRIVATE cxx_std_17)
endif()