file(GLOB NTR_GENERATED_SOURCES CONFIGURE_DEPENDS "${NTR_GENERATED_DIR}/*.cpp")

# Generated code is large and repetitive; -O1 keeps build times reasonable.
add_library(ie1_eur-generated OBJECT ${NTR_GENERATED_SOURCES})
target_link_libraries(ie1_eur-generated PRIVATE ntr-runtime)
target_include_directories(ie1_eur-generated PRIVATE "${NTR_GENERATED_DIR}")
target_compile_options(ie1_eur-generated PRIVATE
    $<$<CXX_COMPILER_ID:GNU,Clang>:-O1 -w -fno-strict-aliasing>
    $<$<CXX_COMPILER_ID:MSVC>:/O1 /w /bigobj>)
if(MINGW)
    # Generated translation units exceed the default COFF section limit.
    target_compile_options(ie1_eur-generated PRIVATE -Wa,-mbig-obj)
endif()

option(NTR_TRACE "Record guest function entries (debugging)" OFF)
if(NTR_TRACE)
    target_compile_definitions(ie1_eur-generated PRIVATE NTR_TRACE)
endif()

add_executable(ie1_eur main.cpp)
target_link_libraries(ie1_eur PRIVATE ntr-runtime ie1_eur-generated)
# Savestates put the fiber stacks back at their addresses, return addresses into this
# executable included (runtime/src/savestate.cpp): it must load at the same address in
# every run. Keep in sync with launcher/prepare.cpp.
if(MINGW)
    # GNU ld only takes --large-address-aware for 32-bit images (64-bit ones have it anyway).
    target_link_options(ie1_eur PRIVATE -Wl,--disable-dynamicbase $<$<CXX_COMPILER_ID:Clang>:-Wl,--large-address-aware>)
elseif(UNIX AND NOT APPLE)
    target_link_options(ie1_eur PRIVATE -no-pie)
endif()
if(WIN32)
    target_link_libraries(ie1_eur PRIVATE shell32)  # CommandLineToArgvW
    # IE1-NTR L16: reuse the original V13 x64 COFF icon resource, no windres path issue.
    if(NOT CMAKE_SIZEOF_VOID_P EQUAL 8)
        message(FATAL_ERROR "IE1-NTR L16 icon resource requires a 64-bit Windows build")
    endif()
    set_target_properties(ie1_eur PROPERTIES OUTPUT_NAME "Inazuma Eleven Recomp")
    set_source_files_properties("${CMAKE_CURRENT_SOURCE_DIR}/ie1_icono.o" PROPERTIES EXTERNAL_OBJECT TRUE)
    target_sources(ie1_eur PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/ie1_icono.o")
endif()
