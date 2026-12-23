cmake_minimum_required(VERSION 3.16)
project(noema_tts_worker C CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

set(GIGA_EDGE_SDK_ROOT "/opt/giga-edge-sdk" CACHE PATH "Path to runtime SDK")
set(GIGA_EDGE_DEPS_BUILD "${GIGA_EDGE_SDK_ROOT}/build_linux_x86_64" CACHE PATH
    "SDK build directory with install/ and dependencies/")

if(NOT CMAKE_PREFIX_PATH)
  set(CMAKE_PREFIX_PATH "${GIGA_EDGE_DEPS_BUILD}/install")
endif()
set(CMAKE_FIND_USE_PACKAGE_REGISTRY OFF)

if(NOT Protobuf_PROTOC_EXECUTABLE AND EXISTS "${GIGA_EDGE_DEPS_BUILD}/dependencies/host_tools_install/bin/protoc")
  set(Protobuf_PROTOC_EXECUTABLE "${GIGA_EDGE_DEPS_BUILD}/dependencies/host_tools_install/bin/protoc")
  set(protobuf_PROTOC_EXECUTABLE "${Protobuf_PROTOC_EXECUTABLE}")
endif()

set(MODULES "tts" CACHE STRING "SDK modules to build")
set(USE_VITS_BACKEND ON CACHE BOOL "Enable VITS neural TTS backend")
set(USE_PRE_SYNTHESIZED_BACKEND OFF CACHE BOOL "Disable pre_synthesized backend")
set(ONNXRUNTIME_ENABLED ON CACHE BOOL "Enable ONNX Runtime backend")
set(TFLITE_ENABLED OFF CACHE BOOL "Disable TFLite backend")
set(LLAMA_CPP_ENABLED OFF CACHE BOOL "Disable llama.cpp backend")
set(NCNN_ENABLED OFF CACHE BOOL "Disable ncnn backend")
set(BUILD_TESTING OFF CACHE BOOL "Disable tests")
set(ARCHIVE_SUPPORT OFF CACHE BOOL "Disable libarchive")

add_subdirectory("${GIGA_EDGE_SDK_ROOT}" giga_edge_sdk)

add_executable(noema-tts-worker main.cpp)
target_link_libraries(noema-tts-worker PRIVATE giga_edge_runtime model_layout_lib)
